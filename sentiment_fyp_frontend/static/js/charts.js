/* =================================================
   charts.js
   Global JavaScript utilities
   ================================================= */

/* 
   Chart.js is loaded via CDN in base.html.
   Individual charts are created in each
   template's script block because they need
   data passed from Flask.
   
   This file contains shared utility functions.
*/

/* Auto dismiss flash messages after 4 seconds */
document.addEventListener('DOMContentLoaded',
    function() {
        if (typeof Chart !== 'undefined') {
            Chart.defaults.color = '#64748b';
            Chart.defaults.borderColor = '#e2e8f0';
        }

        setTimeout(function() {
            const alerts = document.querySelectorAll(
                '.alert-dismissible'
            );
            alerts.forEach(function(alert) {
                const bsAlert = new bootstrap.Alert(
                    alert
                );
                bsAlert.close();
            });
        }, 4000);
    });