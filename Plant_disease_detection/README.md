# Plant Disease Detection System

A complete plant disease detection system that combines machine learning with a real-time web interface. The system identifies diseases in plant leaves through camera input and provides instant feedback.

## Features

- Real-time plant disease detection using webcam
- Image upload for disease analysis
- Detailed disease information and treatment recommendations
- Responsive web interface
- Transfer learning with pre-trained models (MobileNet, ResNet, EfficientNet)

## Project Structure

```
plant_disease_detection/
├── app.py                 # Main Flask application
├── model/
│   ├── trained_model.h5   # Saved model (after training)
│   └── model_utils.py     # Model loading and prediction functions
├── static/
│   ├── css/style.css      # Styling
│   └── js/camera.js       # Camera handling and real-time prediction
├── templates/
│   └── index.html         # Main web interface
├── train_model.py         # Model training script
├── uploads/               # Directory for uploaded images
└── requirements.txt       # Dependencies
```

## Setup Instructions

### Prerequisites

- Python 3.7 or higher
- Pip package manager
- Webcam (for real-time detection)

### Installation

1. Clone the repository or download the source code

2. Create a virtual environment (recommended)
   ```bash
   python -m venv venv
   ```

3. Activate the virtual environment
   - Windows:
     ```bash
     venv\Scripts\activate
     ```
   - macOS/Linux:
     ```bash
     source venv/bin/activate
     ```

4. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```

### Training the Model

1. Prepare your dataset in the following structure:
   ```
   dataset/
   ├── train/
   │   ├── healthy/
   │   │   ├── image1.jpg
   │   │   ├── image2.jpg
   │   │   └── ...
   │   ├── disease1/
   │   │   ├── image1.jpg
   │   │   ├── image2.jpg
   │   │   └── ...
   │   └── ...
   ├── validation/
   │   ├── healthy/
   │   ├── disease1/
   │   └── ...
   └── test/
       ├── healthy/
       ├── disease1/
       └── ...
   ```

2. Train the model using the training script
   ```bash
   python train_model.py --data_dir path/to/dataset --model mobilenet --epochs 20 --batch_size 32 --fine_tune
   ```

   Available options:
   - `--data_dir`: Path to the dataset directory (required)
   - `--model`: Base model to use (mobilenet, resnet, efficientnet)
   - `--epochs`: Number of training epochs
   - `--batch_size`: Batch size for training
   - `--fine_tune`: Enable fine-tuning after initial training
   - `--fine_tune_epochs`: Number of epochs for fine-tuning

### Running the Application

1. Start the Flask application
   ```bash
   python app.py
   ```

2. Open your web browser and navigate to:
   ```
   http://127.0.0.1:5000/
   ```

## Usage

### Real-time Detection

1. Click the "Start Camera" button to activate your webcam
2. Point your camera at a plant leaf
3. The system will analyze the leaf in real-time and display the results

### Image Upload

1. Click the "Choose File" button in the Upload Image section
2. Select an image of a plant leaf from your computer
3. Click "Analyze Image" to process the image
4. View the detection results and disease information

## Dataset Suggestions

- [PlantVillage Dataset](https://github.com/spMohanty/PlantVillage-Dataset) - A publicly available dataset with over 50,000 images of plant leaves
- For custom datasets, aim for at least 1,000 images per class with diverse lighting and background conditions

## Performance Optimization

If you experience performance issues:

1. Try using MobileNet as the base model for faster inference
2. Reduce the image resolution in the preprocessing step
3. Increase the prediction interval in the camera.js file
4. Consider model quantization for improved performance

## Troubleshooting

- **Camera access denied**: Ensure your browser has permission to access the camera
- **No camera available**: Check if your webcam is properly connected and not in use by another application
- **Slow predictions**: Adjust the PREDICTION_INTERVAL in camera.js to reduce processing frequency
- **Model not found**: Make sure you've trained the model and the file exists in the model directory

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- TensorFlow and Keras for the deep learning framework
- Flask for the web application framework
- Bootstrap for the responsive UI components