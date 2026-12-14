// AI SkinCare Advisor — Upload & Skin Intake Controller

document.addEventListener('DOMContentLoaded', () => {
  // Elements
  const tabUpload = document.getElementById('tabUpload');
  const tabCamera = document.getElementById('tabCamera');
  const uploadPanel = document.getElementById('uploadPanel');
  const cameraPanel = document.getElementById('cameraPanel');
  
  const stepImageInput = document.getElementById('stepImageInput');
  const stepSkinProfile = document.getElementById('stepSkinProfile');
  const guidanceTips = document.getElementById('guidanceTips');
  
  const stepBadgeText = document.getElementById('stepBadgeText');
  const pageMainHeading = document.getElementById('pageMainHeading');
  const pageMainSubheading = document.getElementById('pageMainSubheading');

  const fileInput = document.getElementById('fileInput');
  const dropzone = document.getElementById('dropzone');
  const cameraVideo = document.getElementById('cameraVideo');
  const captureCanvas = document.getElementById('captureCanvas');
  const captureBtn = document.getElementById('captureBtn');
  const cameraError = document.getElementById('cameraError');
  const cameraErrorMessage = document.getElementById('cameraErrorMessage');
  
  const summaryThumb = document.getElementById('summaryThumb');
  const changePhotoBtn = document.getElementById('changePhotoBtn');
  const profileForm = document.getElementById('profileForm');
  const submitAnalysisBtn = document.getElementById('submitAnalysisBtn');
  const imageDataInput = document.getElementById('imageDataInput');

  let mediaStream = null;
  let activeMode = 'upload'; // 'upload' | 'camera'

  // Switch to Upload Tab
  function switchToUploadTab() {
    activeMode = 'upload';
    tabUpload.classList.add('active');
    tabCamera.classList.remove('active');
    uploadPanel.style.display = 'block';
    cameraPanel.classList.remove('active');
    stopCamera();
  }

  // Switch to Camera Tab
  function switchToCameraTab() {
    activeMode = 'camera';
    tabCamera.classList.add('active');
    tabUpload.classList.remove('active');
    uploadPanel.style.display = 'none';
    cameraPanel.classList.add('active');
    startCamera();
  }

  tabUpload?.addEventListener('click', switchToUploadTab);
  tabCamera?.addEventListener('click', switchToCameraTab);

  // 1. File Upload & Drag-and-Drop
  dropzone?.addEventListener('click', () => fileInput.click());

  ['dragenter', 'dragover'].forEach(eventName => {
    dropzone?.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add('dragover');
    });
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropzone?.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove('dragover');
    });
  });

  dropzone?.addEventListener('drop', (e) => {
    const files = e.dataTransfer?.files;
    if (files && files.length > 0) {
      handleFileSelected(files[0]);
    }
  });

  fileInput?.addEventListener('change', (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  function handleFileSelected(file) {
    if (!file.type.startsWith('image/')) {
      alert('Please upload a valid image file (JPG, PNG, WebP).');
      return;
    }

    const reader = new FileReader();
    reader.onload = (event) => {
      proceedToQuestionnaire(event.target.result);
    };
    reader.readAsDataURL(file);
  }

  // 2. Camera Controls
  async function startCamera() {
    if (cameraError) cameraError.style.display = 'none';
    try {
      if (mediaStream) {
        stopCamera();
      }

      const constraints = {
        video: {
          width: { ideal: 1280 },
          height: { ideal: 960 },
          facingMode: 'user'
        },
        audio: false
      };

      mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
      cameraVideo.srcObject = mediaStream;
      await cameraVideo.play();
    } catch (err) {
      console.error('Camera access error:', err);
      if (cameraError) {
        cameraError.style.display = 'block';
        cameraErrorMessage.textContent = 
          err.name === 'NotAllowedError' 
            ? 'Camera permission denied. Please allow camera access in your browser settings or use file upload.' 
            : 'Unable to connect to camera. Please ensure no other application is using your camera, or switch to file upload.';
      }
    }
  }

  function stopCamera() {
    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop());
      mediaStream = null;
    }
    if (cameraVideo) {
      cameraVideo.srcObject = null;
    }
  }

  // Snapshot Capture
  captureBtn?.addEventListener('click', () => {
    if (!cameraVideo || !cameraVideo.videoWidth) return;

    captureCanvas.width = cameraVideo.videoWidth;
    captureCanvas.height = cameraVideo.videoHeight;
    const ctx = captureCanvas.getContext('2d');

    // Mirroring to match the selfie view
    ctx.translate(captureCanvas.width, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(cameraVideo, 0, 0, captureCanvas.width, captureCanvas.height);

    const dataUrl = captureCanvas.toDataURL('image/jpeg', 0.95);
    stopCamera();
    proceedToQuestionnaire(dataUrl);
  });

  // 3. Transition: Step 1 -> Step 2 (Questionnaire)
  function proceedToQuestionnaire(dataUrl) {
    imageDataInput.value = dataUrl;
    if (summaryThumb) summaryThumb.src = dataUrl;

    // Switch view
    stepImageInput.style.display = 'none';
    stepSkinProfile.classList.add('active');
    if (guidanceTips) guidanceTips.style.display = 'none';

    // Update text & headers
    if (stepBadgeText) stepBadgeText.textContent = 'Step 2 of 2 • Skin Profile & Concerns';
    if (pageMainHeading) pageMainHeading.textContent = 'Tell Us About Your Skin';
    if (pageMainSubheading) pageMainSubheading.textContent = 'Select your skin type and current concerns to tailor your cosmetic analysis.';

    window.scrollTo({ top: 120, behavior: 'smooth' });
  }

  // 4. Return to Step 1 (Change Photo)
  changePhotoBtn?.addEventListener('click', () => {
    imageDataInput.value = '';
    fileInput.value = '';
    if (summaryThumb) summaryThumb.src = '';

    stepSkinProfile.classList.remove('active');
    stepImageInput.style.display = 'block';
    if (guidanceTips) guidanceTips.style.display = 'grid';

    if (stepBadgeText) stepBadgeText.textContent = 'Step 1 of 2 • Upload or Capture Image';
    if (pageMainHeading) pageMainHeading.textContent = 'Upload or Capture Your Photo';
    if (pageMainSubheading) pageMainSubheading.textContent = 'Choose to either upload a clear photo from your device or open your camera to snap a fresh selfie.';

    if (activeMode === 'camera') {
      switchToCameraTab();
    } else {
      switchToUploadTab();
    }
  });

  // 5. Submit Form with animation
  // 5. Submit Form with Biometric Scanning HUD
  const scanOverlayModal = document.getElementById('scanOverlayModal');
  const scanModalPreview = document.getElementById('scanModalPreview');
  const scanProgressFill = document.getElementById('scanProgressFill');
  const scanPercentText = document.getElementById('scanPercentText');
  const scanStatusSubtitle = document.getElementById('scanStatusSubtitle');
  const stage1 = document.getElementById('stage1');
  const stage2 = document.getElementById('stage2');
  const stage3 = document.getElementById('stage3');
  const stage4 = document.getElementById('stage4');
  const badgeStage1 = document.getElementById('badgeStage1');
  const badgeStage2 = document.getElementById('badgeStage2');
  const badgeStage3 = document.getElementById('badgeStage3');
  const badgeStage4 = document.getElementById('badgeStage4');

  profileForm?.addEventListener('submit', (e) => {
    if (!imageDataInput.value) {
      e.preventDefault();
      alert('Photo is missing. Please capture or upload a face photo first.');
      return;
    }

    const selectedConcerns = document.querySelectorAll('input[name="concerns"]:checked');
    if (selectedConcerns.length === 0) {
      e.preventDefault();
      alert('Please select at least one skin concern you would like the AI to analyze.');
      return;
    }

    // Show Biometric Scanning Modal
    if (scanOverlayModal) {
      if (scanModalPreview && imageDataInput.value) {
        scanModalPreview.src = imageDataInput.value;
      }
      scanOverlayModal.style.display = 'flex';
      document.body.style.overflow = 'hidden';

      // Progressive Biometric Scanning Timeline
      setTimeout(() => {
        if (scanProgressFill) scanProgressFill.style.width = '35%';
        if (scanPercentText) scanPercentText.textContent = '35%';
        if (scanStatusSubtitle) scanStatusSubtitle.textContent = 'Locating facial landmarks & mapping T-zone and cheeks...';
        if (stage1) { stage1.classList.remove('active'); stage1.classList.add('completed'); }
        if (badgeStage1) badgeStage1.textContent = '✓ Verified';
        if (stage2) stage2.classList.add('active');
        if (badgeStage2) badgeStage2.textContent = 'Scanning...';
      }, 750);

      setTimeout(() => {
        if (scanProgressFill) scanProgressFill.style.width = '65%';
        if (scanPercentText) scanPercentText.textContent = '65%';
        if (scanStatusSubtitle) scanStatusSubtitle.textContent = 'Scanning dermis for pores, oiliness, and micro-texture...';
        if (stage2) { stage2.classList.remove('active'); stage2.classList.add('completed'); }
        if (badgeStage2) badgeStage2.textContent = '✓ Detected';
        if (stage3) stage3.classList.add('active');
        if (badgeStage3) badgeStage3.textContent = 'Analyzing...';
      }, 1600);

      setTimeout(() => {
        if (scanProgressFill) scanProgressFill.style.width = '90%';
        if (scanPercentText) scanPercentText.textContent = '90%';
        if (scanStatusSubtitle) scanStatusSubtitle.textContent = 'Matching dermatological active formulas available in India...';
        if (stage3) { stage3.classList.remove('active'); stage3.classList.add('completed'); }
        if (badgeStage3) badgeStage3.textContent = '✓ Assessed';
        if (stage4) stage4.classList.add('active');
        if (badgeStage4) badgeStage4.textContent = 'Formulating...';
      }, 2500);
    }

    submitAnalysisBtn.disabled = true;
    submitAnalysisBtn.innerHTML = `
      <svg class="spinner" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="animation: spin 1s linear infinite; display: inline-block; vertical-align: middle; margin-right: 8px;">
        <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
        <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor"></path>
      </svg>
      <span>Scanning Skin Surfaces...</span>
    `;
  });

  window.addEventListener('beforeunload', stopCamera);
});
