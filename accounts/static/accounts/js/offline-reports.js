
const DB_NAME = "RescueConnectOfflineDB";
const DB_VERSION = 1;
const STORE_NAME = "pendingReports";

let isSyncing = false;
let panelMessage = "";

// Open the local database.
function openOfflineDatabase() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, DB_VERSION);

        request.onupgradeneeded = (event) => {
            const database = event.target.result;

            if (!database.objectStoreNames.contains(STORE_NAME)) {
                database.createObjectStore(STORE_NAME, {
                    keyPath: "localId"
                });
            }
        };

        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}

// Save a report on this device.
async function saveOfflineReport(reportData) {
    const database = await openOfflineDatabase();

    return new Promise((resolve, reject) => {
        const transaction = database.transaction(
            STORE_NAME,
            "readwrite"
        );

        transaction.objectStore(STORE_NAME).add(reportData);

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

// Get all reports waiting to be synchronized.
async function getPendingReports() {
    const database = await openOfflineDatabase();

    return new Promise((resolve, reject) => {
        const transaction = database.transaction(
            STORE_NAME,
            "readonly"
        );

        const request = transaction
            .objectStore(STORE_NAME)
            .getAll();

        let reports = [];

        request.onsuccess = () => {
            reports = request.result;
        };

        transaction.oncomplete = () => {
            database.close();
            resolve(reports);
        };

        transaction.onerror = () => {
            database.close();
            reject(transaction.error);
        };
    });
}

// Delete a report only after all attachments are synchronized.
async function deleteOfflineReport(localId) {
    const database = await openOfflineDatabase();

    return new Promise((resolve, reject) => {
        const transaction = database.transaction(
            STORE_NAME,
            "readwrite"
        );

        transaction.objectStore(STORE_NAME).delete(localId);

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

// Display locally saved reports in the pending reports panel.
async function renderPendingReports() {
    const panel = document.getElementById("offline-reports-panel");
    const count = document.getElementById("offline-report-count");
    const list = document.getElementById("offline-reports-list");
    const summary = document.getElementById("offline-sync-summary");
    const retryButton = document.getElementById("retry-offline-sync");

    if (!panel || !count || !list || !summary || !retryButton) {
        return;
    }

    try {
        const reports = await getPendingReports();

        panel.hidden = reports.length === 0;

        if (reports.length === 0) {
            list.replaceChildren();
            return;
        }

        count.textContent = `${reports.length} Pending`;
        list.replaceChildren();

        reports.forEach((report) => {
            const item = document.createElement("article");
            item.className = "ir-pending-item";

            const details = document.createElement("div");

            const heading = document.createElement("h3");
            heading.textContent =
                report.data.incident_type || "Emergency Report";

            const location = document.createElement("p");
            location.textContent =
                `Location: ${report.data.location || "Not provided"}`;

            const savedDate = document.createElement("p");
            const date = new Date(report.savedAt);

            savedDate.textContent = Number.isNaN(date.getTime())
                ? "Saved on this device"
                : `Saved: ${date.toLocaleString()}`;

            const attachmentCount = document.createElement("p");
            const mediaCount = (report.media || []).length;

            attachmentCount.textContent =
                `${mediaCount} attachment(s) saved`;

            const status = document.createElement("span");
            status.className = "ir-pending-status";
            status.textContent = "Waiting to sync";

            details.append(
                heading,
                location,
                savedDate,
                attachmentCount
            );

            item.append(details, status);
            list.appendChild(item);
        });

        retryButton.hidden = !navigator.onLine;

        summary.textContent = panelMessage ||
            (navigator.onLine
                ? "Your reports are saved locally and waiting to synchronize."
                : "You are offline. Reports will remain saved on this device.");

    } catch (error) {
        console.error("Could not display pending reports:", error);

        summary.textContent =
            "Unable to display saved reports. Please reload this page.";
    }
}

// Upload attachments belonging to an already synchronized incident.
async function uploadOfflineMedia(
    incidentId,
    mediaFiles,
    csrfToken
) {
    for (const attachment of mediaFiles) {
        const uploadData = new FormData();

        uploadData.append("upload_id", attachment.uploadId);

        uploadData.append(
            "media",
            attachment.file,
            attachment.file.name
        );

        const response = await fetch(
            `/citizen/incidents/${incidentId}/upload-media/`,
            {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "X-CSRFToken": csrfToken
                },
                body: uploadData
            }
        );

        let result;

        try {
            result = await response.json();
        } catch {
            throw new Error(
                "The server returned an unexpected media upload response."
            );
        }

        if (!response.ok || !result.success) {
            throw new Error(
                result.message ||
                `Could not upload attachment: ${attachment.file.name}`
            );
        }
    }
}

// Synchronize pending reports with Django.
async function syncPendingReports(form, statusBox) {
    if (isSyncing) {
        return;
    }

    if (!navigator.onLine) {
        panelMessage =
            "You are offline. Reconnect to synchronize your reports.";

        await renderPendingReports();
        return;
    }

    isSyncing = true;

    try {
        const pendingReports = await getPendingReports();

        if (pendingReports.length === 0) {
            panelMessage = "";
            await renderPendingReports();
            return;
        }

        const csrfToken = form.querySelector(
            'input[name="csrfmiddlewaretoken"]'
        )?.value;

        if (!csrfToken) {
            panelMessage =
                "Security token not found. Reload this page and try again.";

            statusBox.hidden = false;
            statusBox.textContent = panelMessage;

            await renderPendingReports();
            return;
        }

        panelMessage =
            `Synchronizing ${pendingReports.length} saved report(s)...`;

        statusBox.hidden = false;
        statusBox.textContent = panelMessage;

        await renderPendingReports();

        let syncedCount = 0;
        let failureMessage = "";

        for (const report of pendingReports) {
            try {
                // Step 1: Synchronize the incident report.
                const response = await fetch(
                    "/citizen/sync-offline-report/",
                    {
                        method: "POST",
                        credentials: "same-origin",
                        headers: {
                            "Content-Type": "application/json",
                            "X-CSRFToken": csrfToken
                        },
                        body: JSON.stringify({
                            submission_id: report.localId,
                            data: report.data
                        })
                    }
                );

                let result;

                try {
                    result = await response.json();
                } catch {
                    failureMessage =
                        "The server returned an unexpected response. " +
                        "Your report remains saved on this device.";

                    break;
                }

                if (!response.ok || !result.success) {
                    failureMessage =
                        result.message ||
                        "A report could not be synchronized. " +
                        "It remains saved on this device.";

                    break;
                }

                // Step 2: Upload attachments after the report exists.
                const mediaFiles = report.media || [];

                if (mediaFiles.length > 0) {
                    await uploadOfflineMedia(
                        result.incident_id,
                        mediaFiles,
                        csrfToken
                    );
                }

                // Step 3: Delete local data only after every upload succeeds.
                await deleteOfflineReport(report.localId);

                syncedCount++;

            } catch (error) {
                console.error(
                    "Report or media synchronization failed:",
                    error
                );

                failureMessage =
                    error.message ||
                    "Connection interrupted. Your report and attachments " +
                    "remain saved on this device.";

                break;
            }
        }

        const remainingReports = await getPendingReports();

        if (remainingReports.length === 0) {
            panelMessage = "";

            if (syncedCount > 0) {
                statusBox.textContent =
                    `${syncedCount} report(s), including their attachments, ` +
                    "successfully synchronized.";
            } else {
                statusBox.textContent =
                    "All saved reports are already synchronized.";
            }

        } else {
            panelMessage = failureMessage ||
                `${syncedCount} report(s) synchronized. ` +
                `${remainingReports.length} report(s) still waiting.`;

            statusBox.textContent = panelMessage;
        }

        await renderPendingReports();

    } catch (error) {
        console.error("Offline synchronization error:", error);

        panelMessage =
            "Could not synchronize reports. They remain saved locally.";

        statusBox.hidden = false;
        statusBox.textContent = panelMessage;

        await renderPendingReports();

    } finally {
        isSyncing = false;
        await renderPendingReports();
    }
}

// Handle online submission, offline saving and automatic synchronization.
document.addEventListener("DOMContentLoaded", async () => {
    const form = document.getElementById("incident-report-form");
    const statusBox = document.getElementById("offline-status");
    const retryButton = document.getElementById("retry-offline-sync");

    if (!form || !statusBox) {
        return;
    }

    let isSubmitting = false;
    let allowValidatedSubmission = false;

    // Central form submission handler.
    form.addEventListener("submit", async (event) => {

        // Allow the validated form to submit normally.
        if (allowValidatedSubmission) {
            allowValidatedSubmission = false;
            isSubmitting = false;
            return;
        }

        event.preventDefault();

        if (isSubmitting) {
            return;
        }

        isSubmitting = true;

        try {
            // Validate attachments before online or offline submission.
            if (window.validateIncidentMedia) {
                await window.validateIncidentMedia();
            }

            // Online: allow Django to receive the original form and files.
            if (navigator.onLine) {
                allowValidatedSubmission = true;
                isSubmitting = false;

                form.requestSubmit();
                return;
            }

            // Offline: separate ordinary report fields from media files.
            statusBox.hidden = false;
            statusBox.textContent =
                "Saving your report and attachments on this device...";

            const formData = new FormData(form);

            const reportData = {};
            const mediaFiles = [];

            formData.forEach((value, key) => {

                if (key === "csrfmiddlewaretoken") {
                    return;
                }

                if (key === "media") {
                    if (value instanceof File && value.size > 0) {
                        mediaFiles.push({
                            uploadId: crypto.randomUUID(),
                            file: value
                        });
                    }

                    return;
                }

                reportData[key] = value;
            });

            // Preserve checkbox values.
            form.querySelectorAll('input[type="checkbox"]').forEach(
                (checkbox) => {
                    reportData[checkbox.name] =
                        checkbox.checked ? "true" : "false";
                }
            );

            // Save report and original File objects together.
            const offlineReport = {
                localId: crypto.randomUUID(),
                data: reportData,
                media: mediaFiles,
                savedAt: new Date().toISOString(),
                syncStatus: "pending"
            };

            await saveOfflineReport(offlineReport);

            panelMessage = "";

            statusBox.textContent =
                "Your report and attachments have been saved on this device. " +
                "They have NOT yet been submitted to the rescue system. " +
                "They will synchronize when internet returns.";

            form.reset();

            // Clear the attachment previews after successful local saving.
            const mediaPreview =
                document.getElementById("media-preview");

            if (mediaPreview) {
                mediaPreview.replaceChildren();
            }

            isSubmitting = false;

            await renderPendingReports();

        } catch (error) {
            console.error("Form submission or offline saving failed:", error);

            statusBox.hidden = false;
            statusBox.textContent =
                error.message ||
                "Could not save your report. Please try again.";

            isSubmitting = false;
        }
    });

    // Manually retry synchronization.
    if (retryButton) {
        retryButton.addEventListener("click", () => {
            if (!navigator.onLine) {
                panelMessage =
                    "You are offline. Reconnect before retrying.";

                renderPendingReports();
                return;
            }

            syncPendingReports(form, statusBox);
        });
    }

    // Display saved reports when the page loads.
    await renderPendingReports();

    // Try synchronization when this page loads.
    if (navigator.onLine) {
        syncPendingReports(form, statusBox);
    }

    // Automatically synchronize when internet returns.
    window.addEventListener("online", () => {
        syncPendingReports(form, statusBox);
    });

    // Update the panel when the connection is lost.
    window.addEventListener("offline", () => {
        panelMessage =
            "You are offline. Reports will remain saved on this device.";

        renderPendingReports();
    });
});
