import os
import numpy as np
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications import MobileNetV2, ResNet50, EfficientNetB0
from tensorflow.keras.layers import Dense, GlobalAveragePooling2D, Dropout
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.callbacks import ModelCheckpoint, EarlyStopping, ReduceLROnPlateau
import argparse
import time

# Constants
IMG_SIZE = (224, 224)  # Standard input size for many pre-trained models
BATCH_SIZE = 32
EPOCHS = 20
LEARNING_RATE = 0.0001

def create_data_generators(data_dir, img_size=IMG_SIZE, batch_size=BATCH_SIZE):
    """
    Create train, validation, and test data generators
    
    Args:
        data_dir: Directory containing train, validation, and test folders
        img_size: Target image size
        batch_size: Batch size for training
        
    Returns:
        train_generator, validation_generator, test_generator, class_names
    """
    # Data augmentation for training
    train_datagen = ImageDataGenerator(
        rescale=1./255,
        rotation_range=20,
        width_shift_range=0.2,
        height_shift_range=0.2,
        shear_range=0.2,
        zoom_range=0.2,
        horizontal_flip=True,
        fill_mode='nearest'
    )
    
    # Only rescaling for validation and test
    valid_datagen = ImageDataGenerator(rescale=1./255)
    test_datagen = ImageDataGenerator(rescale=1./255)
    
    # Create generators
    train_generator = train_datagen.flow_from_directory(
        os.path.join(data_dir, 'train'),
        target_size=img_size,
        batch_size=batch_size,
        class_mode='categorical',
        shuffle=True
    )
    
    validation_generator = valid_datagen.flow_from_directory(
        os.path.join(data_dir, 'validation'),
        target_size=img_size,
        batch_size=batch_size,
        class_mode='categorical',
        shuffle=False
    )
    
    test_generator = test_datagen.flow_from_directory(
        os.path.join(data_dir, 'test'),
        target_size=img_size,
        batch_size=batch_size,
        class_mode='categorical',
        shuffle=False
    )
    
    # Get class names
    class_names = list(train_generator.class_indices.keys())
    print(f"Classes: {class_names}")
    
    return train_generator, validation_generator, test_generator, class_names

def create_model(base_model_name, num_classes, img_size=IMG_SIZE):
    """
    Create a model using transfer learning
    
    Args:
        base_model_name: Name of the base model to use ('mobilenet', 'resnet', 'efficientnet')
        num_classes: Number of output classes
        img_size: Input image size
        
    Returns:
        Compiled model
    """
    # Input shape
    input_shape = img_size + (3,)  # RGB images
    
    # Select base model
    if base_model_name.lower() == 'mobilenet':
        base_model = MobileNetV2(weights='imagenet', include_top=False, input_shape=input_shape)
    elif base_model_name.lower() == 'resnet':
        base_model = ResNet50(weights='imagenet', include_top=False, input_shape=input_shape)
    elif base_model_name.lower() == 'efficientnet':
        base_model = EfficientNetB0(weights='imagenet', include_top=False, input_shape=input_shape)
    else:
        raise ValueError(f"Unsupported base model: {base_model_name}")
    
    # Freeze base model layers
    for layer in base_model.layers:
        layer.trainable = False
    
    # Add custom layers
    x = base_model.output
    x = GlobalAveragePooling2D()(x)
    x = Dense(1024, activation='relu')(x)
    x = Dropout(0.5)(x)
    x = Dense(512, activation='relu')(x)
    x = Dropout(0.3)(x)
    predictions = Dense(num_classes, activation='softmax')(x)
    
    # Create model
    model = Model(inputs=base_model.input, outputs=predictions)
    
    # Compile model
    model.compile(
        optimizer=Adam(learning_rate=LEARNING_RATE),
        loss='categorical_crossentropy',
        metrics=['accuracy']
    )
    
    return model

def train_model(model, train_generator, validation_generator, epochs=EPOCHS):
    """
    Train the model with callbacks for early stopping and checkpointing
    
    Args:
        model: Compiled model
        train_generator: Training data generator
        validation_generator: Validation data generator
        epochs: Number of epochs to train
        
    Returns:
        Training history
    """
    # Create model directory if it doesn't exist
    os.makedirs('model', exist_ok=True)
    
    # Callbacks
    checkpoint = ModelCheckpoint(
        'model/trained_model.h5',
        monitor='val_accuracy',
        save_best_only=True,
        mode='max',
        verbose=1
    )
    
    early_stopping = EarlyStopping(
        monitor='val_loss',
        patience=5,
        restore_best_weights=True,
        verbose=1
    )
    
    reduce_lr = ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.2,
        patience=3,
        min_lr=1e-6,
        verbose=1
    )
    
    # Train model
    history = model.fit(
        train_generator,
        steps_per_epoch=train_generator.samples // train_generator.batch_size,
        validation_data=validation_generator,
        validation_steps=validation_generator.samples // validation_generator.batch_size,
        epochs=epochs,
        callbacks=[checkpoint, early_stopping, reduce_lr]
    )
    
    return history

def fine_tune_model(model, train_generator, validation_generator, epochs=10):
    """
    Fine-tune the model by unfreezing some of the top layers of the base model
    
    Args:
        model: Trained model
        train_generator: Training data generator
        validation_generator: Validation data generator
        epochs: Number of epochs to fine-tune
        
    Returns:
        Fine-tuning history
    """
    # Unfreeze the top layers of the base model
    for layer in model.layers[:-20]:  # Keep the bottom layers frozen
        layer.trainable = False
    for layer in model.layers[-20:]:  # Unfreeze the top 20 layers
        layer.trainable = True
    
    # Recompile model with a lower learning rate
    model.compile(
        optimizer=Adam(learning_rate=LEARNING_RATE / 10),
        loss='categorical_crossentropy',
        metrics=['accuracy']
    )
    
    # Callbacks
    checkpoint = ModelCheckpoint(
        'model/fine_tuned_model.h5',
        monitor='val_accuracy',
        save_best_only=True,
        mode='max',
        verbose=1
    )
    
    early_stopping = EarlyStopping(
        monitor='val_loss',
        patience=5,
        restore_best_weights=True,
        verbose=1
    )
    
    # Fine-tune model
    history = model.fit(
        train_generator,
        steps_per_epoch=train_generator.samples // train_generator.batch_size,
        validation_data=validation_generator,
        validation_steps=validation_generator.samples // validation_generator.batch_size,
        epochs=epochs,
        callbacks=[checkpoint, early_stopping]
    )
    
    return history

def evaluate_model(model, test_generator, class_names):
    """
    Evaluate the model on the test set
    
    Args:
        model: Trained model
        test_generator: Test data generator
        class_names: List of class names
        
    Returns:
        Test loss and accuracy
    """
    # Reset the generator
    test_generator.reset()
    
    # Evaluate model
    results = model.evaluate(test_generator, verbose=1)
    print(f"Test Loss: {results[0]:.4f}")
    print(f"Test Accuracy: {results[1]:.4f}")
    
    # Get predictions
    test_generator.reset()
    predictions = model.predict(test_generator, verbose=1)
    predicted_classes = np.argmax(predictions, axis=1)
    
    # Get true classes
    true_classes = test_generator.classes
    
    # Compute confusion matrix
    from sklearn.metrics import confusion_matrix, classification_report
    cm = confusion_matrix(true_classes, predicted_classes)
    
    # Plot confusion matrix
    plt.figure(figsize=(10, 8))
    plt.imshow(cm, interpolation='nearest', cmap=plt.cm.Blues)
    plt.title('Confusion Matrix')
    plt.colorbar()
    tick_marks = np.arange(len(class_names))
    plt.xticks(tick_marks, class_names, rotation=45)
    plt.yticks(tick_marks, class_names)
    
    # Add text annotations
    thresh = cm.max() / 2.
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            plt.text(j, i, format(cm[i, j], 'd'),
                     horizontalalignment="center",
                     color="white" if cm[i, j] > thresh else "black")
    
    plt.tight_layout()
    plt.ylabel('True label')
    plt.xlabel('Predicted label')
    plt.savefig('model/confusion_matrix.png')
    
    # Print classification report
    report = classification_report(true_classes, predicted_classes, target_names=class_names)
    print("\nClassification Report:")
    print(report)
    
    # Save report to file
    with open('model/classification_report.txt', 'w') as f:
        f.write(report)
    
    return results

def plot_training_history(history, fine_tuning_history=None):
    """
    Plot training and validation accuracy/loss
    
    Args:
        history: Training history
        fine_tuning_history: Fine-tuning history (optional)
    """
    # Create figure with 2 subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))
    
    # Plot training & validation accuracy
    ax1.plot(history.history['accuracy'])
    ax1.plot(history.history['val_accuracy'])
    
    # If fine-tuning history is provided, add it to the plot
    if fine_tuning_history:
        # Get the last epoch's values
        last_acc = history.history['accuracy'][-1]
        last_val_acc = history.history['val_accuracy'][-1]
        
        # Create a list of epochs for fine-tuning
        fine_tuning_epochs = range(len(history.history['accuracy']), 
                                  len(history.history['accuracy']) + len(fine_tuning_history.history['accuracy']))
        
        # Plot fine-tuning accuracy
        ax1.plot(fine_tuning_epochs, fine_tuning_history.history['accuracy'])
        ax1.plot(fine_tuning_epochs, fine_tuning_history.history['val_accuracy'])
    
    ax1.set_title('Model Accuracy')
    ax1.set_ylabel('Accuracy')
    ax1.set_xlabel('Epoch')
    ax1.legend(['Train', 'Validation', 'Train (Fine-tuning)', 'Validation (Fine-tuning)'] 
              if fine_tuning_history else ['Train', 'Validation'], loc='lower right')
    
    # Plot training & validation loss
    ax2.plot(history.history['loss'])
    ax2.plot(history.history['val_loss'])
    
    # If fine-tuning history is provided, add it to the plot
    if fine_tuning_history:
        # Get the last epoch's values
        last_loss = history.history['loss'][-1]
        last_val_loss = history.history['val_loss'][-1]
        
        # Plot fine-tuning loss
        ax2.plot(fine_tuning_epochs, fine_tuning_history.history['loss'])
        ax2.plot(fine_tuning_epochs, fine_tuning_history.history['val_loss'])
    
    ax2.set_title('Model Loss')
    ax2.set_ylabel('Loss')
    ax2.set_xlabel('Epoch')
    ax2.legend(['Train', 'Validation', 'Train (Fine-tuning)', 'Validation (Fine-tuning)'] 
              if fine_tuning_history else ['Train', 'Validation'], loc='upper right')
    
    plt.tight_layout()
    plt.savefig('model/training_history.png')
    plt.show()

def save_model_summary(model, filename='model/model_summary.txt'):
    """
    Save model summary to a file
    
    Args:
        model: Model to summarize
        filename: Output file name
    """
    # Redirect stdout to a file
    import sys
    original_stdout = sys.stdout
    with open(filename, 'w') as f:
        sys.stdout = f
        model.summary()
        sys.stdout = original_stdout

def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Train a plant disease detection model')
    parser.add_argument('--data_dir', type=str, required=True, help='Directory containing train, validation, and test folders')
    parser.add_argument('--model', type=str, default='mobilenet', choices=['mobilenet', 'resnet', 'efficientnet'], 
                        help='Base model to use for transfer learning')
    parser.add_argument('--epochs', type=int, default=EPOCHS, help='Number of epochs to train')
    parser.add_argument('--batch_size', type=int, default=BATCH_SIZE, help='Batch size for training')
    parser.add_argument('--fine_tune', action='store_true', help='Whether to fine-tune the model after initial training')
    parser.add_argument('--fine_tune_epochs', type=int, default=10, help='Number of epochs to fine-tune')
    
    args = parser.parse_args()
    
    # Print training configuration
    print(f"\nTraining Configuration:")
    print(f"Data Directory: {args.data_dir}")
    print(f"Base Model: {args.model}")
    print(f"Epochs: {args.epochs}")
    print(f"Batch Size: {args.batch_size}")
    print(f"Fine-tuning: {args.fine_tune}")
    if args.fine_tune:
        print(f"Fine-tuning Epochs: {args.fine_tune_epochs}")
    print("\n")
    
    # Create data generators
    train_generator, validation_generator, test_generator, class_names = create_data_generators(
        args.data_dir, 
        img_size=IMG_SIZE, 
        batch_size=args.batch_size
    )
    
    # Create model
    model = create_model(args.model, len(class_names), img_size=IMG_SIZE)
    
    # Save model summary
    os.makedirs('model', exist_ok=True)
    save_model_summary(model)
    
    # Train model
    print("\nStarting model training...")
    start_time = time.time()
    history = train_model(model, train_generator, validation_generator, epochs=args.epochs)
    training_time = time.time() - start_time
    print(f"Training completed in {training_time:.2f} seconds")
    
    # Fine-tune model if requested
    if args.fine_tune:
        print("\nStarting model fine-tuning...")
        start_time = time.time()
        fine_tuning_history = fine_tune_model(model, train_generator, validation_generator, epochs=args.fine_tune_epochs)
        fine_tuning_time = time.time() - start_time
        print(f"Fine-tuning completed in {fine_tuning_time:.2f} seconds")
    else:
        fine_tuning_history = None
    
    # Plot training history
    plot_training_history(history, fine_tuning_history)
    
    # Evaluate model
    print("\nEvaluating model on test set...")
    results = evaluate_model(model, test_generator, class_names)
    
    # Save class names
    with open('model/class_names.txt', 'w') as f:
        f.write('\n'.join(class_names))
    
    print("\nTraining and evaluation completed successfully!")
    print(f"Model saved to model/trained_model.h5")
    if args.fine_tune:
        print(f"Fine-tuned model saved to model/fine_tuned_model.h5")
    print(f"Evaluation metrics saved to model/classification_report.txt")
    print(f"Confusion matrix saved to model/confusion_matrix.png")
    print(f"Training history plot saved to model/training_history.png")

if __name__ == '__main__':
    main()