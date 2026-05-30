(function flexible() {
    var root = document.documentElement;
    var metaEl = document.querySelector('meta[name="viewport"]');
    
    function setFontSize() {
        var width = window.innerWidth;
        var fontSize;
        
        if (width < 1024) {
            fontSize = width / 37.5;
        } else if (width > 1920) {
            fontSize = 1920 / 37.5;
        } else {
            fontSize = width / 37.5;
        }
        
        root.style.fontSize = fontSize + 'px';
    }
    
    setFontSize();
    
    window.addEventListener('resize', function() {
        setFontSize();
    });
    
    window.addEventListener('orientationchange', function() {
        setTimeout(setFontSize, 100);
    });
    
    function updateTime() {
        var timeElement1 = document.querySelector('.showTime1');
        var timeElement2 = document.querySelector('.showTime2');
        var now = new Date();
        var year = now.getFullYear();
        var month = String(now.getMonth() + 1).padStart(2, '0');
        var day = String(now.getDate()).padStart(2, '0');
        var hours = String(now.getHours()).padStart(2, '0');
        var minutes = String(now.getMinutes()).padStart(2, '0');
        var seconds = String(now.getSeconds()).padStart(2, '0');
        
        var dateString = year + '年' + month + '月' + day + '日';
        var timeString = hours + ':' + minutes + ':' + seconds;
        
        if (timeElement1) {
            timeElement1.textContent = dateString;
        }
        if (timeElement2) {
            timeElement2.textContent = timeString;
        }
    }
    
    updateTime();
    setInterval(updateTime, 1000);
})();
