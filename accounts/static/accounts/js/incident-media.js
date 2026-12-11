
document.addEventListener("DOMContentLoaded", () => {
    const form =
    document.getElementById("incident-report-form") ||
    document.getElementById("public-incident-report-form");

if (!form) return;

    const photoCamera = document.getElementById("photo-camera");
    const photoGallery = document.getElementById("photo-gallery");
    const videoGallery = document.getElementById("video-gallery");
    const recordedVideo = document.getElementById("recorded-video");

    const startButton = document.getElementById("start-video-recording");
    const stopButton = document.getElementById("stop-video-recording");

    const recordingPreview = document.getElementById("recording-preview");
    const recordingStatus = document.getElementById("recording-status");
    const mediaPreview = document.getElementById("media-preview");
    const mediaMessage = document.getElementById("media-upload-message");

    const MAX_PHOTO_SIZE = 5 * 1024 * 1024;
    const MAX_VIDEO_SIZE = 25 * 1024 * 1024;
    const MAX_VIDEO_DURATION = 60;

    let mediaRecorder = null;
    let cameraStream = null;
    let recordedChunks = [];
    let recordingTimer = null;

    const fileInputs = [
        photoCamera,
        photoGallery,
        videoGallery,
        recordedVideo
    ];

    function showMessage(message, isError = false) {
        mediaMessage.textContent = message;
        mediaMessage.style.color = isError ? "#e63946" : "";
    }

    function getAllFiles() {
        return fileInputs.flatMap(input =>
            Array.from(input.files || []).map(file => ({
                file,
                input
            }))
        );
    }

    function updateInputFiles(input, files) {
        const transfer = new DataTransfer();

        files.forEach(file => transfer.items.add(file));

        input.files = transfer.files;
    }

    function getVideoDuration(file) {
        return new Promise((resolve, reject) => {
            const video = document.createElement("video");
            const url = URL.createObjectURL(file);

            video.preload = "metadata";

            video.onloadedmetadata = () => {
                const duration = video.duration;
                URL.revokeObjectURL(url);
                resolve(duration);
            };

            video.onerror = () => {
                URL.revokeObjectURL(url);
                reject(new Error("Could not read video duration."));
            };

            video.src = url;
        });
    }

    async function validateFile(file) {
        if (file.type.startsWith("image/")) {
            if (file.size > MAX_PHOTO_SIZE) {
                throw new Error(
                    `${file.name}: Photo must not exceed 5 MB.`
                );
            }

            return;
        }

        if (file.type.startsWith("video/")) {
            if (file.size > MAX_VIDEO_SIZE) {
                throw new Error(
                    `${file.name}: Video must not exceed 25 MB.`
                );
            }

            const duration = await getVideoDuration(file);

            if (duration > MAX_VIDEO_DURATION) {
                throw new Error(
                    `${file.name}: Video must not exceed 60 seconds.`
                );
            }

            return;
        }

        throw new Error(`${file.name}: Unsupported file type.`);
    }

    async function validateAllFiles() {
        const files = getAllFiles();

        for (const item of files) {
            await validateFile(item.file);
        }
    }

    function renderPreviews() {
        mediaPreview.innerHTML = "";

        getAllFiles().forEach(({ file, input }) => {
            const item = document.createElement("div");
            item.className = "ir-media-item";

            const url = URL.createObjectURL(file);
            let preview;

            if (file.type.startsWith("image/")) {
                preview = document.createElement("img");
                preview.src = url;
                preview.alt = file.name;
            } else {
                preview = document.createElement("video");
                preview.src = url;
                preview.controls = true;
                preview.preload = "metadata";
            }

            const filename = document.createElement("p");
            filename.textContent = file.name;

            const removeButton = document.createElement("button");
            removeButton.type = "button";
            removeButton.className = "ir-media-remove";
            removeButton.textContent = "Remove";

            removeButton.addEventListener("click", () => {
                const currentFiles = Array.from(input.files);
                currentFiles.splice(
                    currentFiles.indexOf(file),
                    1
                );

                updateInputFiles(input, currentFiles);
                renderPreviews();
                showMessage("Attachment removed.");
            });

            item.append(preview, filename, removeButton);
            mediaPreview.appendChild(item);
        });
    }

    fileInputs.forEach(input => {
        if (!input) return;

        input.addEventListener("change", async () => {
            try {
                await validateAllFiles();
                renderPreviews();
                showMessage("Attachments ready for submission.");
            } catch (error) {
                updateInputFiles(input, []);
                renderPreviews();
                showMessage(error.message, true);
            }
        });
    });

    // Start recording using the device camera.
    startButton.addEventListener("click", async () => {
        if (
            !navigator.mediaDevices?.getUserMedia ||
            typeof MediaRecorder === "undefined"
        ) {
            showMessage(
                "Video recording is not supported by this browser.",
                true
            );
            return;
        }

        try {
            cameraStream = await navigator.mediaDevices.getUserMedia({
                video:true,
                audio: true
            });

            recordedChunks = [];

            recordingPreview.srcObject = cameraStream;
            recordingPreview.hidden = false;
            await recordingPreview.play();

            let options = {};

            if (
                MediaRecorder.isTypeSupported(
                    "video/webm;codecs=vp8"
                )
            ) {
                options.mimeType = "video/webm;codecs=vp8";
            }

            mediaRecorder = new MediaRecorder(cameraStream, options);

            mediaRecorder.ondataavailable = event => {
                if (event.data.size > 0) {
                    recordedChunks.push(event.data);
                }
            };

            mediaRecorder.onstop = () => {
                const mimeType =
                    mediaRecorder.mimeType || "video/webm";

                const extension =
                    mimeType.includes("mp4") ? "mp4" : "webm";

                const videoFile = new File(
                    recordedChunks,
                    `recorded-emergency-${Date.now()}.${extension}`,
                    { type: mimeType }
                );

                const transfer = new DataTransfer();
                transfer.items.add(videoFile);
                recordedVideo.files = transfer.files;

                cameraStream?.getTracks().forEach(track => track.stop());
                cameraStream = null;

                recordingPreview.srcObject = null;
                recordingPreview.hidden = true;

                startButton.disabled = false;
                stopButton.disabled = true;
                stopButton.style.display = "none";

                clearTimeout(recordingTimer);

                renderPreviews();
                showMessage("Recorded video added successfully.");
                recordingStatus.hidden = true;
            };

            mediaRecorder.start();

            startButton.disabled = true;
            stopButton.disabled = false;
            stopButton.style.display = "inline-block";

            recordingStatus.hidden = false;
            recordingStatus.textContent =
                "Recording... Maximum 60 seconds.";

            // Automatically stop after 60 seconds.
            recordingTimer = setTimeout(() => {
                if (mediaRecorder?.state === "recording") {
                    mediaRecorder.stop();
                }
            }, MAX_VIDEO_DURATION * 1000);

        } catch (error) {
            console.error("Camera recording error:", error);

            cameraStream?.getTracks().forEach(track => track.stop());
            cameraStream = null;

            recordingPreview.srcObject = null;
            recordingPreview.hidden = true;

            startButton.disabled = false;
            stopButton.disabled = true;

            showMessage(
                "Unable to access the camera or microphone. Check browser permissions.",
                true
            );
        }
    });

    // Stop recording manually.
    stopButton.addEventListener("click", () => {
        if (mediaRecorder?.state === "recording") {
            mediaRecorder.stop();
        }
    });

    // Make media validation available to the form submission handler.
    window.validateIncidentMedia = async function () {

        if (mediaRecorder?.state === "recording") {
            throw new Error(
                "Please stop recording before submitting."
            );
        }

        await validateAllFiles();
    };
});
