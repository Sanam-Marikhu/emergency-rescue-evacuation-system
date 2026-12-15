
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("public-incident-report-form");

    if (!form) return;

    const DB_NAME = "RescueConnectPublicOfflineDB";
    const DB_VERSION = 1;
    const STORE_NAME = "pendingPublicReports";

    const mediaInputs = [
        "photo-camera",
        "photo-gallery",
        "video-gallery",
        "recorded-video"
    ];

    const mediaMessage = document.getElementById(
    "offline-report-message"
    );

    const successPanel = document.getElementById(
        "offline-sync-success"
    );

    const referenceDisplay = document.getElementById(
        "offline-public-reference"
    );

    const copyReferenceButton = document.getElementById(
        "copy-offline-reference"
    );

    const trackLink = document.getElementById(
        "offline-track-link"
    );
    const recentReportButton = document.getElementById(
        "show-recent-report"
    );

    let isSyncing = false;

    // Display offline reporting messages.
   function showMessage(message, isError = false) {
    if (!mediaMessage) return;

    mediaMessage.textContent = message;
    mediaMessage.classList.toggle("is-error", isError);
    mediaMessage.classList.toggle("is-success", !isError);
}
    // Display successful offline report synchronization.
    function showSyncSuccess(reference) {
    localStorage.setItem(
        "rescueconnectLastPublicReference",
        reference
    );

    if (!successPanel || !referenceDisplay || !trackLink) {
        showMessage(
            `Emergency report synchronized. Tracking reference: ${reference}`
        );
        return;
    }

    referenceDisplay.textContent = reference;

    trackLink.href = `/track-emergency/${encodeURIComponent(reference)}/`;

    successPanel.hidden = false;

    successPanel.scrollIntoView({
        behavior: "smooth",
        block: "center"
    });

    showMessage("Your emergency report has been submitted successfully.");
}

    // Copy the public tracking reference.
    if (copyReferenceButton && referenceDisplay) {
        copyReferenceButton.addEventListener("click", async () => {
            const reference = referenceDisplay.textContent;

            try {
                await navigator.clipboard.writeText(reference);

                copyReferenceButton.textContent = "Copied!";

            } catch (error) {
                console.error("Could not copy reference:", error);

                showMessage(
                    "Unable to copy automatically. Please select and copy the reference manually.",
                    true
                );
            }
        });
    }

    // Open the anonymous reporting database.
    function openDatabase() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(DB_NAME, DB_VERSION);

            request.onupgradeneeded = () => {
                const database = request.result;

                if (!database.objectStoreNames.contains(STORE_NAME)) {
                    database.createObjectStore(STORE_NAME, {
                        keyPath: "submissionId"
                    });
                }
            };

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    // Save a report in IndexedDB.
    async function savePendingReport(report) {
        const database = await openDatabase();

        return new Promise((resolve, reject) => {
            const transaction = database.transaction(
                STORE_NAME,
                "readwrite"
            );

            transaction.objectStore(STORE_NAME).put(report);

            transaction.oncomplete = () => {
                database.close();
                resolve();
            };

            transaction.onerror = () => {
                database.close();
                reject(transaction.error);
            };

            transaction.onabort = () => {
                database.close();
                reject(transaction.error);
            };
        });
    }

    // Retrieve all pending anonymous reports.
    async function getPendingReports() {
        const database = await openDatabase();

        return new Promise((resolve, reject) => {
            const transaction = database.transaction(
                STORE_NAME,
                "readonly"
            );

            const request = transaction
                .objectStore(STORE_NAME)
                .getAll();

            request.onsuccess = () => {
                resolve(request.result);
            };

            request.onerror = () => reject(request.error);

            transaction.oncomplete = () => database.close();
            transaction.onabort = () => database.close();
        });
    }

    // Delete a report after successful server synchronization.
    async function deletePendingReport(submissionId) {
        const database = await openDatabase();

        return new Promise((resolve, reject) => {
            const transaction = database.transaction(
                STORE_NAME,
                "readwrite"
            );

            transaction.objectStore(STORE_NAME).delete(submissionId);

            transaction.oncomplete = () => {
                database.close();
                resolve();
            };

            transaction.onerror = () => {
                database.close();
                reject(transaction.error);
            };
        });
    }

    // Generate a unique submission ID.
    function generateSubmissionId() {
        if (crypto.randomUUID) {
            return crypto.randomUUID();
        }

        const bytes = new Uint8Array(16);
        crypto.getRandomValues(bytes);

        bytes[6] = (bytes[6] & 0x0f) | 0x40;
        bytes[8] = (bytes[8] & 0x3f) | 0x80;

        const hex = Array.from(bytes, byte =>
            byte.toString(16).padStart(2, "0")
        ).join("");

        return [
            hex.slice(0, 8),
            hex.slice(8, 12),
            hex.slice(12, 16),
            hex.slice(16, 20),
            hex.slice(20)
        ].join("-");
    }

    // Collect media from all four file inputs.
    function collectMedia() {
        const media = [];

        mediaInputs.forEach(inputId => {
            const input = document.getElementById(inputId);

            if (!input) return;

            Array.from(input.files || []).forEach(file => {
                media.push({
                    uploadId: generateSubmissionId(),
                    file: file
                });
            });
        });

        return media;
    }


    // Collect report information and attachments.
    function collectReportData() {
        const formData = new FormData(form);
        const data = {};

        for (const [key, value] of formData.entries()) {
            if (key === "csrfmiddlewaretoken" || key === "media") {
                continue;
            }

            data[key] = value;
        }

        return {
            submissionId: generateSubmissionId(),
            data: data,
            media: collectMedia(),
            savedAt: new Date().toISOString(),
            syncStatus: "pending"
        };
    }


    // Save the report locally when the browser is offline.
    form.addEventListener("submit", async (event) => {
        if (navigator.onLine) {
            // Preserve the existing online Django submission.
            return;
        }

        event.preventDefault();

        const submitButton = form.querySelector(
            'button[type="submit"]'
        );

        try {
            if (window.validateIncidentMedia) {
                await window.validateIncidentMedia();
            }

            if (submitButton) {
                submitButton.disabled = true;
                submitButton.textContent = "Saving Report...";
            }

            const report = collectReportData();

            await savePendingReport(report);

            // Clear the form only after IndexedDB confirms the save.
            form.reset();

            mediaInputs.forEach(inputId => {
                const input = document.getElementById(inputId);

                if (input) {
                    input.dispatchEvent(new Event("change"));
                }
            });

            showMessage(
                "Your emergency report has been saved on this device. " +
                "It is awaiting synchronization when internet returns."
            );

        } catch (error) {
            console.error("Offline report saving failed:", error);

            showMessage(
                "Unable to save your report locally. " +
                "Please keep this page open and try again.",
                true
            );

        } finally {
            if (submitButton) {
                submitButton.disabled = false;
                submitButton.textContent = "Submit Emergency Report";
            }
        }
    });


    // Synchronize one pending report with Django.
    async function syncOneReport(report) {
        const payload = new FormData();

        payload.append("submission_id", report.submissionId);

        // Add all report fields.
        Object.entries(report.data).forEach(([key, value]) => {
            payload.append(key, value);
        });

        // Add attachment files and their matching UUIDs.
        report.media.forEach(item => {
            payload.append("media", item.file, item.file.name);
            payload.append("upload_ids", item.uploadId);
        });

        // Include the current CSRF token.
        const csrfInput = form.querySelector(
            '[name="csrfmiddlewaretoken"]'
        );

        if (!csrfInput) {
            throw new Error("CSRF token is unavailable.");
        }

        payload.append(
            "csrfmiddlewaretoken",
            csrfInput.value
        );

        const response = await fetch(
            "/report-emergency/sync-offline/",
            {
                method: "POST",
                body: payload,
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                }
            }
        );

        let result;

        try {
            result = await response.json();
        } catch {
            throw new Error(
                "The server returned an invalid response."
            );
        }

        if (!response.ok || !result.success) {
            throw new Error(
                result.message || "Report synchronization failed."
            );
        }

        // Delete only after the server confirms success.
        await deletePendingReport(report.submissionId);

        return result;
    }

    // Synchronize all pending anonymous reports.
    async function syncPendingReports() {
        if (isSyncing || !navigator.onLine) return;

        isSyncing = true;

        try {
            const reports = await getPendingReports();

            for (const report of reports) {
                if (!navigator.onLine) break;

                try {
                    const result = await syncOneReport(report);

                    showSyncSuccess(result.public_reference);

                } catch (error) {
                    console.error(
                        "Public report synchronization failed:",
                        error
                    );

                    showMessage(
                        "A saved emergency report is still awaiting " +
                        "synchronization. It will be retried.",
                        true
                    );

                    // Keep failed reports in IndexedDB.
                    break;
                }
            }

        } finally {
            isSyncing = false;
        }
    }
    // Automatically synchronize when internet connectivity returns.
    window.addEventListener("online", () => {
        syncPendingReports();
    });

    // Synchronize pending reports when the page loads online.
    if (navigator.onLine) {
        syncPendingReports();
    }

    // Make the functions available to the next script section.
    window.RescueConnectPublicOffline = {
        form,
        showMessage,
        savePendingReport,
        getPendingReports,
        deletePendingReport,
        generateSubmissionId,
        collectMedia,
        collectReportData,
        syncPendingReports,
        mediaInputs,
        isSyncing
    };
});
