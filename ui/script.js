// script.js
window.addEventListener('pywebviewready', function() {
    console.log('WebView is ready!');
    updateDeviceStatus();
});

function updateDeviceStatus() {
    // We can call Python to get actual device info
    pywebview.api.get_device_info().then(function(info) {
        document.getElementById('device-name').innerText = info.name || 'No Device';
        
        const storagePct = info.storage_pct || 0;
        document.getElementById('storage-pct').innerText = storagePct + '%';
        document.getElementById('storage-bar').style.width = storagePct + '%';
        
        const statusDot = document.querySelector('.status-dot');
        if (info.name) {
            statusDot.className = 'status-dot online';
        } else {
            statusDot.className = 'status-dot offline';
        }
    });
}

// Auto-refresh status every 5 seconds
setInterval(updateDeviceStatus, 5000);

function showView(view) {
    // This can handle internal SPA routing if needed
    console.log("Switching to " + view);
}
