import os
import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model as keras_load_model
from tensorflow.keras.preprocessing.image import img_to_array

# Constants
IMG_SIZE = (256, 256)  # Updated to match the model's expected input size
CLASS_NAMES = ['healthy', 'black_spot', 'powdery_mildew', 'rust']  # Example classes

def load_model(model_path):
    """
    Load the trained model from disk
    
    Args:
        model_path: Path to the saved model file
        
    Returns:
        Loaded model ready for inference
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file not found at {model_path}")
    
    try:
        # Load model with custom object scope to handle any custom layers
        original_model = keras_load_model(model_path)
        
        # Print model summary to debug input shape issues
        print(f"Model loaded successfully from {model_path}")
        print(f"Original model input shape: {original_model.input_shape}")
        
        # Create a size-agnostic wrapper model with GlobalAveragePooling2D
        # This will make the model work with any input size
        inputs = tf.keras.Input(shape=(None, None, 3))  # Dynamic height and width
        
        # Add a fixed resize layer to ensure consistent input size
        x = tf.keras.layers.Resizing(IMG_SIZE[0], IMG_SIZE[1])(inputs)
        
        # Use the original model but with our new input
        x = original_model(x)
        
        # Create the new model
        model = tf.keras.Model(inputs=inputs, outputs=x)
        
        print(f"Created size-agnostic wrapper model with input shape: {model.input_shape}")
        print(f"Model will automatically resize inputs to: {IMG_SIZE}")
        
        return model
    except Exception as e:
        raise Exception(f"Error loading model: {str(e)}")

def preprocess_image(image, target_size=IMG_SIZE):
    """
    Preprocess an image for model prediction
    
    Args:
        image: Input image (can be a file path or OpenCV image)
        target_size: Target size for resizing (not strictly required with our wrapper model)
        
    Returns:
        Preprocessed image ready for model input
    """
    # If image is a file path, load it
    if isinstance(image, str):
        if not os.path.exists(image):
            raise FileNotFoundError(f"Image file not found at {image}")
        image = cv2.imread(image)
        if image is None:
            raise ValueError(f"Failed to load image from {image}")
    
    # Check if image is valid
    if image is None or image.size == 0:
        raise ValueError("Invalid image input")
    
    # Convert BGR to RGB (OpenCV loads as BGR, but models expect RGB)
    image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Convert to array and normalize to [0,1]
    img_array = img_to_array(image_rgb) / 255.0
    
    # Expand dimensions to match model's expected input shape (batch dimension)
    img_array = np.expand_dims(img_array, axis=0)
    
    # Our wrapper model will handle resizing, so we don't need to enforce exact dimensions
    # Just ensure we have a valid image with 3 color channels
    if img_array.ndim != 4 or img_array.shape[-1] != 3:
        raise ValueError(f"Input must be a 4D tensor with 3 color channels, got shape {img_array.shape}")
    
    return img_array

def predict_disease(model, image):
    """
    Make a prediction on an image using the loaded model
    
    Args:
        model: Loaded model
        image: Input image (can be a file path or OpenCV image)
        
    Returns:
        Tuple of (predicted_class, confidence)
    """
    try:
        # Preprocess the image
        processed_image = preprocess_image(image)
        
        # Make prediction
        predictions = model.predict(processed_image)
        
        # Get the predicted class and confidence
        if len(predictions.shape) > 1 and predictions.shape[1] > 1:  # Multi-class
            predicted_class_idx = np.argmax(predictions[0])
            confidence = float(predictions[0][predicted_class_idx])
            predicted_class = CLASS_NAMES[predicted_class_idx]
        else:  # Binary classification
            confidence = float(predictions[0][0])
            predicted_class = 'diseased' if confidence > 0.5 else 'healthy'
            # Adjust confidence to be relative to the prediction
            if predicted_class == 'healthy':
                confidence = 1 - confidence
        
        return predicted_class, confidence
    except ValueError as e:
        # Handle input shape errors
        print(f"Input shape error: {e}")
        raise ValueError(f"Failed to process image for prediction: {e}")
    except Exception as e:
        # Handle other errors
        print(f"Prediction error: {e}")
        raise Exception(f"Error during prediction: {e}")

def get_disease_info(disease_name):
    """
    Get information about a specific plant disease
    
    Args:
        disease_name: Name of the disease
        
    Returns:
        Dictionary with disease information
    """
    # This could be expanded to read from a database or external API
    disease_info = {
        'healthy': {
            'description': 'The plant appears healthy with no visible signs of disease.',
            'treatment': 'Continue regular care and monitoring.',
            'prevention': 'Maintain good growing conditions and regular inspections.'
        },
        'black_spot': {
            'description': 'Black spot is a fungal disease that causes black spots on leaves, which eventually yellow and drop.',
            'treatment': 'Remove affected leaves, apply fungicide, ensure good air circulation.',
            'prevention': 'Avoid overhead watering, space plants properly, apply preventative fungicide.'
        },
        'powdery_mildew': {
            'description': 'Powdery mildew appears as white powdery spots on leaves and stems.',
            'treatment': 'Apply fungicide, remove heavily infected parts, improve air circulation.',
            'prevention': 'Plant resistant varieties, avoid overhead watering, ensure proper spacing.'
        },
        'rust': {
            'description': 'Rust is a fungal disease causing orange, yellow, or brown spots on leaves.',
            'treatment': 'Remove infected leaves, apply fungicide, improve air circulation.',
            'prevention': 'Plant resistant varieties, avoid overhead watering, apply preventative fungicide.'
        },
        'diseased': {
            'description': 'The plant shows signs of disease. Further diagnosis may be needed.',
            'treatment': 'Isolate the plant, remove affected parts, and consider appropriate treatment based on specific symptoms.',
            'prevention': 'Maintain good plant hygiene, proper spacing, and regular monitoring.'
        }
    }
    
    return disease_info.get(disease_name, {
        'description': 'Unknown disease. Consider consulting with a plant specialist.',
        'treatment': 'Isolate the plant to prevent spread. Consult with a specialist.',
        'prevention': 'Regular monitoring and maintaining plant health can prevent many diseases.'
    })