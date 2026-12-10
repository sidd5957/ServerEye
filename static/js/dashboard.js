document.addEventListener("DOMContentLoaded", function () {

    // Find all progress bars
    const progressBars = document.querySelectorAll(".progress-bar");

    progressBars.forEach(function (bar) {

        // Get value from data-width
        const value = bar.getAttribute("data-width");

        // Set progress bar width
        if (value !== null) {
            bar.style.width = value + "%";
        }

    });

});