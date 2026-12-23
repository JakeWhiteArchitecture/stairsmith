        try {
            if (sessionStorage.getItem('stairsmith_terms_ok') !== '1') {
                location.replace('index.html');
            }
        } catch (e) { /* storage unavailable - allow through */ }
    
