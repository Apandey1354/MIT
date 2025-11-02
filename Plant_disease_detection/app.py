import os
import cv2
import numpy as np
from flask import Flask, render_template, Response, jsonify, request
from werkzeug.utils import secure_filename
import time
from model.model_utils import load_model, predict_disease

app = Flask(__name__)

# Configuration
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg'}

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Global variables
camera = None
model = None

# Load the model when app starts
def _load_model():
    global model
    try:
        model = load_model('model/trained_model.h5')
        print("Model loaded successfully!")
    except FileNotFoundError:
        print("Warning: Model file not found. You need to train the model first.")
        print("The application will run, but predictions will not work until a model is available.")
        model = None

# Register the function to run before first request
with app.app_context():
    _load_model()

# Helper functions
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def gen_frames():  
    global camera
    while True:
        if camera is None:
            break
            
        success, frame = camera.read()
        if not success:
            break
        else:
            # Process frame for prediction (every few frames to reduce load)
            if int(time.time() * 10) % 5 == 0 and model is not None:  # Process every ~0.5 seconds
                try:
                    # Make prediction
                    prediction, confidence = predict_disease(model, frame)
                    
                    # Add prediction text to frame if confidence is high enough
                    if confidence > 0.5:  # 50% confidence threshold
                        text = f"{prediction} ({confidence:.2f})"
                        cv2.putText(frame, text, (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                except Exception as e:
                    print(f"Prediction error: {e}")
            elif model is None:
                # Add text indicating model is not loaded
                cv2.putText(frame, "Model not loaded", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            # Encode frame to JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            
            # Yield the frame in the byte format
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/start_camera')
def start_camera():
    global camera
    if camera is None:
        camera = cv2.VideoCapture(0)  # 0 is usually the default webcam
        return jsonify({'status': 'success', 'message': 'Camera started'})
    return jsonify({'status': 'warning', 'message': 'Camera already running'})

@app.route('/stop_camera')
def stop_camera():
    global camera
    if camera is not None:
        camera.release()
        camera = None
        return jsonify({'status': 'success', 'message': 'Camera stopped'})
    return jsonify({'status': 'warning', 'message': 'Camera not running'})

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'})
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Check if model is loaded
        if model is None:
            return jsonify({
                'status': 'error',
                'error': 'Model not loaded. Please train the model first.'
            })
            
        # Load image and make prediction
        try:
            image = cv2.imread(filepath)
            prediction, confidence = predict_disease(model, image)
            
            return jsonify({
                'status': 'success',
                'prediction': prediction,
                'confidence': float(confidence),
                'filename': filename
            })
        except Exception as e:
            return jsonify({
                'status': 'error',
                'error': str(e)
            })
    
    return jsonify({'error': 'File type not allowed'})

if __name__ == '__main__':
    app.run(debug=True)