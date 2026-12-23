        (function () {
            // Read + accept terms in the modal. Both confirmations live at the
            // bottom of the terms and are gated behind scrolling to the end.
            var openBtn   = document.getElementById('open-terms');
            var modal     = document.getElementById('terms-modal');
            var body      = document.getElementById('terms-body');
            var acceptBox = document.getElementById('tick-terms');
            var acceptRow = document.getElementById('modal-accept-row');
            var compBox   = document.getElementById('tick-competency');
            var compRow   = document.getElementById('modal-competency-row');
            var acceptNote= document.getElementById('accept-note');
            var doneBtn   = document.getElementById('terms-done');
            var cue       = document.getElementById('scroll-cue');
            var fill      = document.getElementById('read-progress-fill');
            var closeBtn  = document.getElementById('close-terms');

            var launchMm  = document.getElementById('launch-mm');
            var launchImp = document.getElementById('launch-imp');
            var preview   = document.getElementById('preview-launch');
            var gated     = [launchMm, launchImp, preview].filter(Boolean);

            var reachedEnd = false;     // scrolled to the bottom this session
            var termsDone  = false;     // both boxes accepted via the modal

            function atBottom() {
                return body.scrollTop + body.clientHeight >= body.scrollHeight - 6;
            }
            function updateProgress() {
                var max = body.scrollHeight - body.clientHeight;
                var pct = max <= 0 ? 100 : Math.min(100, (body.scrollTop / max) * 100);
                fill.style.width = pct + '%';
            }
            function bothChecked() { return acceptBox.checked && compBox.checked; }
            function syncDone() { doneBtn.disabled = !bothChecked(); }
            function unlockAcceptance() {
                reachedEnd = true;
                acceptBox.disabled = false;
                compBox.disabled = false;
                acceptRow.classList.remove('disabled');
                compRow.classList.remove('disabled');
                acceptNote.classList.add('hidden');
                cue.classList.add('hidden');
                fill.style.width = '100%';
            }
            body.addEventListener('scroll', function () {
                updateProgress();
                if (!reachedEnd && atBottom()) unlockAcceptance();
            });

            function openModal() {
                modal.classList.add('open');
                requestAnimationFrame(function () {
                    if (termsDone) {
                        // Review mode \u2014 keep both confirmations accepted
                        unlockAcceptance();
                        acceptBox.checked = true;
                        compBox.checked = true;
                        doneBtn.disabled = false;
                        return;
                    }
                    // Fresh read \u2014 force scrolling from the top
                    reachedEnd = false;
                    acceptBox.checked = false;
                    compBox.checked = false;
                    acceptBox.disabled = true;
                    compBox.disabled = true;
                    acceptRow.classList.add('disabled');
                    compRow.classList.add('disabled');
                    acceptNote.classList.remove('hidden');
                    doneBtn.disabled = true;
                    body.scrollTop = 0;
                    fill.style.width = '0%';
                    cue.classList.remove('hidden');
                    // If the text is short enough to need no scrolling, allow it
                    if (body.scrollHeight <= body.clientHeight + 6) unlockAcceptance();
                });
            }
            function closeModal() { modal.classList.remove('open'); }

            acceptBox.addEventListener('change', syncDone);
            compBox.addEventListener('change', syncDone);

            doneBtn.addEventListener('click', function () {
                if (!bothChecked()) return;
                termsDone = true;
                closeModal();
                openBtn.classList.add('done');
                openBtn.setAttribute('aria-expanded', 'false');
                document.getElementById('gate-num-1').innerHTML = '&#10003;';
                document.getElementById('gate-title-1').textContent = 'Terms read & accepted';
                document.getElementById('gate-sub-1').textContent = 'Click to review again';
                syncLaunch();
            });

            openBtn.addEventListener('click', openModal);
            closeBtn.addEventListener('click', closeModal);
            modal.addEventListener('click', function (e) { if (e.target === modal) closeModal(); });

            function syncLaunch() {
                var ok = termsDone;
                gated.forEach(function (el) {
                    if (ok) { el.removeAttribute('aria-disabled'); }
                    else { el.setAttribute('aria-disabled', 'true'); }
                });
                preview.classList.toggle('ready', ok);
                preview.textContent = ok ? 'Launch StairSmith \u2192' : 'Accept terms to launch';
            }

            gated.forEach(function (el) {
                el.addEventListener('click', function (e) {
                    if (el.getAttribute('aria-disabled') === 'true') { e.preventDefault(); return; }
                    // Record acceptance for the tool's session gate
                    // (app.html bounces back here without it).
                    try { sessionStorage.setItem('stairsmith_terms_ok', '1'); } catch (err) {}
                    // Carry the chosen unit system into the tool (app.js reads
                    // localStorage 'stairsmith_units' on load). Buttons without
                    // a data-units (the preview link) leave the choice unchanged.
                    var u = el.getAttribute('data-units');
                    if (u === 'mm' || u === 'imperial') {
                        try { localStorage.setItem('stairsmith_units', u); } catch (err) {}
                    }
                });
            });

            syncLaunch();
        })();
    
