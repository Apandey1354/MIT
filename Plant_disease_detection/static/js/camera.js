// DOM Elements
const startCameraBtn = document.getElementById('startCamera');
const stopCameraBtn = document.getElementById('stopCamera');
const videoFeed = document.getElementById('videoFeed');
const cameraPlaceholder = document.getElementById('cameraPlaceholder');
const uploadForm = document.getElementById('uploadForm');
const imageUpload = document.getElementById('imageUpload');
const resultsContainer = document.getElementById('resultsContainer');
const noResults = document.getElementById('noResults');
const results = document.getElementById('results');
const predictionResult = document.getElementById('predictionResult');
const confidenceBar = document.getElementById('confidenceBar');
const diseaseDescription = document.getElementById('diseaseDescription');
const diseaseTreatment = document.getElementById('diseaseTreatment');
const diseasePrevention = document.getElementById('diseasePrevention');

// Global variables
let isStreaming = false;
let streamInterval = null;
let lastPredictionTime = 0;
const PREDICTION_INTERVAL = 1000; // 1 second between predictions

// Disease information cache
const diseaseInfoCache = {};

// Start camera stream
startCameraBtn.addEventListener('click', async () => {
    try {
        // Request camera access
        const response = await fetch('/start_camera');
        const data = await response.json();
        
        if (data.status === 'success') {
            // Show video feed
            videoFeed.src = '/video_feed';
            videoFeed.style.display = 'block';
            cameraPlaceholder.style.display = 'none';
            
            // Update button states
            startCameraBtn.disabled = true;
            stopCameraBtn.disabled = false;
            
            // Set streaming flag
            isStreaming = true;
            
            // Start prediction interval
            startPredictionInterval();
        } else {
            showError('Failed to start camera: ' + data.message);
        }
    } catch (error) {
        showError('Error accessing camera: ' + error.message);
        console.error('Camera error:', error);
    }
});

// Stop camera stream
stopCameraBtn.addEventListener('click', async () => {
    try {
        // Stop camera
        const response = await fetch('/stop_camera');
        const data = await response.json();
        
        // Reset UI regardless of response
        resetCameraUI();
        
        // Clear prediction interval
        if (streamInterval) {
            clearInterval(streamInterval);
            streamInterval = null;
        }
    } catch (error) {
        console.error('Error stopping camera:', error);
        // Still reset UI on error
        resetCameraUI();
    }
});

// Reset camera UI
function resetCameraUI() {
    // Hide video feed
    videoFeed.src = '';
    videoFeed.style.display = 'none';
    cameraPlaceholder.style.display = 'flex';
    
    // Update button states
    startCameraBtn.disabled = false;
    stopCameraBtn.disabled = true;
    
    // Set streaming flag
    isStreaming = false;
}

// Start prediction interval for live camera feed
function startPredictionInterval() {
    if (streamInterval) {
        clearInterval(streamInterval);
    }
    
    streamInterval = setInterval(async () => {
        if (!isStreaming) return;
        
        const now = Date.now();
        if (now - lastPredictionTime < PREDICTION_INTERVAL) return;
        
        try {
            // Capture current frame from video feed
            const canvas = document.createElement('canvas');
            const context = canvas.getContext('2d');
            canvas.width = videoFeed.videoWidth || 640;
            canvas.height = videoFeed.videoHeight || 480;
            
            // Draw video frame to canvas
            context.drawImage(videoFeed, 0, 0, canvas.width, canvas.height);
            
            // Convert canvas to blob
            canvas.toBlob(async (blob) => {
                if (!blob) return;
                
                // Create form data
                const formData = new FormData();
                formData.append('file', blob, 'frame.jpg');
                
                // Send to prediction endpoint
                const response = await fetch('/predict', {
                    method: 'POST',
                    body: formData
                });
                
                const data = await response.json();
                if (data.status === 'success') {
                    // Update results
                    updateResults(data.prediction, data.confidence);
                    lastPredictionTime = Date.now();
                }
            }, 'image/jpeg', 0.8);
        } catch (error) {
            console.error('Prediction error:', error);
        }
    }, 200); // Check every 200ms, but only predict based on PREDICTION_INTERVAL
}

// Handle image upload
uploadForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    if (!imageUpload.files || imageUpload.files.length === 0) {
        showError('Please select an image to upload');
        return;
    }
    
    // Show loading state
    showLoading();
    
    try {
        const formData = new FormData();
        formData.append('file', imageUpload.files[0]);
        
        const response = await fetch('/predict', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        if (data.status === 'success') {
            // Update results
            updateResults(data.prediction, data.confidence);
        } else {
            showError(data.error || 'Failed to analyze image');
        }
    } catch (error) {
        showError('Error analyzing image: ' + error.message);
        console.error('Upload error:', error);
    } finally {
        // Hide loading state
        hideLoading();
    }
});

// Update results UI
async function updateResults(prediction, confidence) {
    // Show results container
    noResults.classList.add('d-none');
    results.classList.remove('d-none');
    
    // Update prediction text
    predictionResult.textContent = prediction;
    predictionResult.className = prediction.toLowerCase().includes('healthy') ? 'healthy' : 'diseased';
    
    // Update confidence bar
    const confidencePercent = Math.round(confidence * 100);
    confidenceBar.style.width = `${confidencePercent}%`;
    confidenceBar.textContent = `${confidencePercent}%`;
    
    // Set confidence bar color based on confidence level
    if (confidencePercent >= 70) {
        confidenceBar.className = 'progress-bar bg-success';
    } else if (confidencePercent >= 40) {
        confidenceBar.className = 'progress-bar bg-warning';
    } else {
        confidenceBar.className = 'progress-bar bg-danger';
    }
    
    // Get disease information
    await updateDiseaseInfo(prediction);
}

// Update disease information
async function updateDiseaseInfo(diseaseName) {
    // Check cache first
    if (diseaseInfoCache[diseaseName]) {
        displayDiseaseInfo(diseaseInfoCache[diseaseName]);
        return;
    }
    
    try {
        // In a real implementation, this would fetch from an API
        // For now, we'll use hardcoded information based on the disease name
        const diseaseInfo = getHardcodedDiseaseInfo(diseaseName);
        
        // Cache the result
        diseaseInfoCache[diseaseName] = diseaseInfo;
        
        // Display the information
        displayDiseaseInfo(diseaseInfo);
    } catch (error) {
        console.error('Error fetching disease info:', error);
        // Display generic information
        displayDiseaseInfo({
            description: 'Information not available for this condition.',
            treatment: 'Consult with a plant specialist for proper diagnosis and treatment.',
            prevention: 'Regular monitoring and maintaining plant health can prevent many diseases.'
        });
    }
}

// Display disease information
function displayDiseaseInfo(info) {
    diseaseDescription.textContent = info.description;
    diseaseTreatment.textContent = info.treatment;
    diseasePrevention.textContent = info.prevention;
}

// Get hardcoded disease information (in a real app, this would come from an API)
function getHardcodedDiseaseInfo(diseaseName) {
    const diseaseInfo = {
        'healthy': {
            description: 'The plant appears healthy with no visible signs of disease.',
            treatment: 'Continue regular care and monitoring.',
            prevention: 'Maintain good growing conditions and regular inspections.'
        },
        'black_spot': {
            description: 'Black spot is a fungal disease that causes black spots on leaves, which eventually yellow and drop.',
            treatment: 'Remove affected leaves, apply fungicide, ensure good air circulation.',
            prevention: 'Avoid overhead watering, space plants properly, apply preventative fungicide.'
        },
        'powdery_mildew': {
            description: 'Powdery mildew appears as white powdery spots on leaves and stems.',
            treatment: 'Apply fungicide, remove heavily infected parts, improve air circulation.',
            prevention: 'Plant resistant varieties, avoid overhead watering, ensure proper spacing.'
        },
        'rust': {
            description: 'Rust is a fungal disease causing orange, yellow, or brown spots on leaves.',
            treatment: 'Remove infected leaves, apply fungicide, improve air circulation.',
            prevention: 'Plant resistant varieties, avoid overhead watering, apply preventative fungicide.'
        },
        'diseased': {
            description: 'The plant shows signs of disease. Further diagnosis may be needed.',
            treatment: 'Isolate the plant, remove affected parts, and consider appropriate treatment based on specific symptoms.',
            prevention: 'Maintain good plant hygiene, proper spacing, and regular monitoring.'
        }
    };
    
    // Try to match the disease name with our hardcoded data
    const key = Object.keys(diseaseInfo).find(k => diseaseName.toLowerCase().includes(k));
    
    return key ? diseaseInfo[key] : {
        description: 'Unknown disease. Consider consulting with a plant specialist.',
        treatment: 'Isolate the plant to prevent spread. Consult with a specialist.',
        prevention: 'Regular monitoring and maintaining plant health can prevent many diseases.'
    };
}

// Show error message
function showError(message) {
    // You could implement a toast or alert here
    alert(message);
}

// Show loading state
function showLoading() {
    // Disable form submission
    const submitBtn = uploadForm.querySelector('button[type="submit"]');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="loading"></span> Analyzing...';
}

// Hide loading state
function hideLoading() {
    // Re-enable form submission
    const submitBtn = uploadForm.querySelector('button[type="submit"]');
    submitBtn.disabled = false;
    submitBtn.innerHTML = 'Analyze Image';
}

// Handle errors when video feed fails to load
videoFeed.addEventListener('error', (e) => {
    console.error('Video feed error:', e);
    resetCameraUI();
    showError('Failed to load video feed. Please try again.');
});

// Check if camera is available
document.addEventListener('DOMContentLoaded', () => {
    // Check if getUserMedia is supported
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        startCameraBtn.disabled = true;
        startCameraBtn.title = 'Camera access not supported in this browser';
        cameraPlaceholder.innerHTML = '<div><p>Camera access is not supported in this browser.</p><p>Please use a modern browser or upload an image instead.</p></div>';
    }
});