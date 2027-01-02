
        // ─── LOADING OVERLAY (terms are accepted on the landing page) ───
        window.pyodideLoaded = false;

        function onPyodideReady() {
            window.pyodideLoaded = true;
            var spinner = document.getElementById('startup-spinner');
            var text = document.getElementById('startup-loading-text');
            spinner.classList.add('done');
            text.textContent = 'Ready';
            text.classList.add('ready');
            // Terms were accepted on the landing page - reveal the app
            // after a beat so "Ready" registers.
            setTimeout(revealApp, 450);
        }

        function revealApp() {
            document.getElementById('startup-screen').classList.add('hidden');
            // Slide the side tray out and stagger its controls in
            // (desktop only - the mobile drawer has its own transition).
            if (window.innerWidth > 768) {
                var bootPanel = document.getElementById('panel');
                var bootItems = bootPanel.querySelectorAll('.section, .panel-actions');
                bootPanel.classList.add('boot');
                bootItems.forEach(function (el, i) {
                    el.classList.add('ctrl-boot');
                    el.style.animationDelay = (0.25 + i * 0.07) + 's';
                });
                setTimeout(function () {
                    bootPanel.classList.remove('boot');
                    bootItems.forEach(function (el) {
                        el.classList.remove('ctrl-boot');
                        el.style.animationDelay = '';
                    });
                }, 2400);
            }
            if (window.pyodideReady) updatePreview();
            // On mobile, open the drawer so the sidebar is visible on start
            if (window.innerWidth <= 768) {
                setTimeout(function() { toggleDrawer(); }, 100);
            }
            // Auto-open the setup wizard on first load
            setTimeout(function() { openWizard(true); }, 600);
        }

        // ─── PANEL COLLAPSE / DRAWER TOGGLE ───
        function togglePanelCollapse() {
            if (window.innerWidth <= 768) {
                toggleDrawer();
            } else {
                var panel = document.getElementById('panel');
                panel.classList.toggle('collapsed');
                // Trigger a resize so the 3D viewport fills the freed space
                setTimeout(function() { window.dispatchEvent(new Event('resize')); }, 320);
            }
        }

        // ─── MOBILE DRAWER ───
        function toggleDrawer() {
            var panel = document.getElementById('panel');
            var btn = document.getElementById('hamburger-btn');
            var backdrop = document.getElementById('drawer-backdrop');
            var isOpen = panel.classList.toggle('drawer-open');
            btn.classList.toggle('open', isOpen);
            backdrop.style.display = 'block';
            // Force reflow so transition fires
            void backdrop.offsetWidth;
            backdrop.classList.toggle('visible', isOpen);
            if (!isOpen) {
                backdrop.addEventListener('transitionend', function hide() {
                    if (!panel.classList.contains('drawer-open')) backdrop.style.display = 'none';
                    backdrop.removeEventListener('transitionend', hide);
                });
            }
        }

        function closeDrawer() {
            var panel = document.getElementById('panel');
            if (!panel.classList.contains('drawer-open')) return;
            toggleDrawer();
        }

        function toggleMeasureMobile() {
            var btn = document.getElementById('mobile-measure-btn');
            // Simulate pressing M key
            var evt = new KeyboardEvent('keydown', { key: 'm', code: 'KeyM', bubbles: true });
            document.dispatchEvent(evt);
            btn.classList.toggle('active');
        }

        let pendingDownloadBlob = null;
        let pendingDownloadExt = 'ifc';
        function showDownloadReminder(blob, ext) {
            pendingDownloadBlob = blob;
            pendingDownloadExt = ext || 'ifc';
            document.getElementById('download-reminder').classList.add('open');
        }
        function confirmDownload() {
            document.getElementById('download-reminder').classList.remove('open');
            if (pendingDownloadBlob) {
                const url = URL.createObjectURL(pendingDownloadBlob);
                const a = document.createElement('a');
                a.href = url;
                a.download = getDownloadFilename(pendingDownloadExt);
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
                pendingDownloadBlob = null;
            }
        }

        // Startup screen is visible by default — no DOMContentLoaded trigger needed

        // ─── THREE.JS SETUP ───
        let scene, camera, renderer, controls;
        let overlayScene;   // drawn last, never shaded: dimensions and measure markers
        let staircaseGroup = null;
        let updateTimeout = null;

        function initThree() {
            const container = document.getElementById('viewport');
            const w = container.clientWidth;
            const h = container.clientHeight;

            scene = new THREE.Scene();
            scene.background = new THREE.Color(0x0a0a1a);
            overlayScene = new THREE.Scene();

            camera = new THREE.PerspectiveCamera(45, w / h, 1, 50000);
            camera.position.set(2000, 2000, 2000);

            renderer = new THREE.WebGLRenderer({ antialias: true });
            renderer.setSize(w, h);
            renderer.setPixelRatio(window.devicePixelRatio);
            container.appendChild(renderer.domElement);

            controls = new THREE.OrbitControls(camera, renderer.domElement);
            controls.enableDamping = true;
            controls.dampingFactor = 0.05;
            controls.target.set(400, 1000, -500);
            controls.update();

            // Lights
            const ambient = new THREE.AmbientLight(0x404040, 0.6);
            scene.add(ambient);

            const dir1 = new THREE.DirectionalLight(0xffffff, 0.8);
            dir1.position.set(2000, 3000, 1000);
            scene.add(dir1);

            const dir2 = new THREE.DirectionalLight(0x8888ff, 0.3);
            dir2.position.set(-1000, 1000, -2000);
            scene.add(dir2);

            // Ground grid
            const grid = new THREE.GridHelper(5000, 50, 0x222244, 0x111133);
            scene.add(grid);

            // Axes helper
            const axes = new THREE.AxesHelper(500);
            scene.add(axes);

            window.addEventListener('resize', () => {
                const w = container.clientWidth;
                const h = container.clientHeight;
                camera.aspect = w / h;
                camera.updateProjectionMatrix();
                renderer.setSize(w, h);
                if (_ao.pass) _ao.pass.setSize(_ao.reduced ? Math.round(w / 2) : w, _ao.reduced ? Math.round(h / 2) : h);
                markViewDirty();
            });
            ['pointerdown', 'pointermove', 'pointerup', 'wheel'].forEach(function (ev) {
                renderer.domElement.addEventListener(ev, markViewDirty, { passive: true });
            });

            _updateAOButton();
            animate();
        }

        function animate() {
            requestAnimationFrame(animate);
            controls.update();
            _runAnims(performance.now());
            // Scale dimension sprites to maintain constant screen size
            if (dimensionGroup) {
                dimensionGroup.traverse(child => {
                    if (child.isSprite && child.userData.isDimLabel) {
                        const dist = camera.position.distanceTo(child.position);
                        const scale = dist * 0.15;
                        child.scale.set(scale * 2, scale * 0.25, 1);
                    }
                });
            }
            if (!aoActive()) {
                renderFrame();
                return;
            }
            // With AO: shaded frames while the view moves if this device keeps up
            // (see _aoPace), otherwise plain ones; one shaded frame once it settles;
            // then nothing until the view changes again.
            const now = performance.now();
            const sig = _viewSignature();
            if (sig !== _ao.lastSig || _anims.length || controls.autoRotate) {
                if (_ao.moving) _aoPace(now - _ao.lastFrame);
                _ao.moving = true;
                _ao.lastFrame = now;
                _ao.lastSig = sig;
                _ao.lastChange = now;
                _ao.shaded = _ao.live;
                renderFrame(_ao.live);
            } else {
                _ao.moving = false;
                if (!_ao.shaded && now - _ao.lastChange > 180) {
                    renderFrame(true);
                    _ao.shaded = true;
                }
            }
        }

        // Live AO stays on while frames keep up. Judged on the median of 8 moving
        // frames: under ~35 fps the AO drops to half resolution, under ~18 fps (or
        // still slow at half) it is drawn only once the view settles. Remembered per
        // device so a slow phone is not made to stutter again; toggling AO retries.
        function _aoPace(dt) {
            if (!_ao.live || dt > 2000) return;    // a switched-away tab, not a slow frame
            _ao.samples.push(dt);
            if (_ao.samples.length < 8) return;
            const median = _ao.samples.slice().sort((a, b) => a - b)[4];
            _ao.samples = [];
            if (median <= 28) return;
            if (!_ao.reduced && median <= 55) {
                _setAOMode('reduced');
            } else {
                _setAOMode('settle');
            }
        }

        function _setAOMode(mode) {
            _ao.live = mode !== 'settle';
            _ao.reduced = mode !== 'full';
            _ao.samples = [];
            if (_ao.pass) {
                const size = renderer.getSize(new THREE.Vector2());
                const k = _ao.reduced ? 0.5 : 1;
                _ao.pass.setSize(Math.round(size.x * k), Math.round(size.y * k));
            }
            try { localStorage.setItem('stairsmith_ao_mode', mode); } catch (e) {}
        }

        // ─── AMBIENT OCCLUSION ───
        // Screen-space AO. Drawn live while orbiting where the device keeps up, and
        // otherwise once the view settles (see animate()). The passes load on first use.
        const _AO_CDN = 'https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/';
        const _AO_SCRIPTS = [
            ['postprocessing/Pass.js', 'sha384-HUR8WVDx2FD1OlSm1nohJJ2a3aIfeClGjv/oVFdTHd3skt+4i7/z0dl/ux4nd2ti'],
            ['shaders/CopyShader.js', 'sha384-nhO9toQuMo5osCuA0l+YFpSqscZWxDu251Bnho2gD3kSPv1neEwHg0LyEmrA+mPj'],
            ['math/SimplexNoise.js', 'sha384-o5gViontwLwU3Z8McqwM/rtuxIptKAXp3BJdeyXdEukqzlSLHsAUP27WxNrvg5zM'],
            ['shaders/SSAOShader.js', 'sha384-QJHOkdPsx51pQSATTCNMomyvcOrMD34+38JFwM0qCSHO9AORZ75psXd+BqTj/uhg'],
            ['postprocessing/SSAOPass.js', 'sha384-FOfA/KeY2vXqB0oljp5J+SZ+W3EoTNj5gACDurc3L8eAONa77OY1YvI0YCg2eoeM'],
        ];
        const _AO_STRENGTH = 1.44;  // 1 = three.js default; higher darkens corners more
        const _ao = { wanted: true, pass: null, loading: false, failed: false,
                      lastSig: '', lastChange: 0, shaded: false, version: 0,
                      live: true, reduced: false, samples: [], moving: false, lastFrame: 0 };
        try {
            _ao.wanted = localStorage.getItem('stairsmith_ao') !== 'off';
            const mode = localStorage.getItem('stairsmith_ao_mode');
            if (mode === 'reduced' || mode === 'settle') { _ao.reduced = true; _ao.live = mode === 'reduced'; }
        } catch (e) {}

        function markViewDirty() { _ao.version++; }

        function _viewSignature() {
            const e = camera.matrixWorld.elements;
            let sig = _ao.version + ':';
            for (let i = 0; i < 16; i++) sig += e[i].toFixed(3) + ',';
            return sig;
        }

        function aoActive() {
            if (!_ao.wanted || _ao.failed) return false;
            if (_ao.pass) return true;
            if (!_ao.loading) _loadAO();
            return false;
        }

        function _loadScript(url, integrity) {
            return new Promise(function (resolve, reject) {
                const el = document.createElement('script');
                el.src = url;
                el.integrity = integrity;
                el.crossOrigin = 'anonymous';
                el.onload = resolve;
                el.onerror = function () { reject(new Error('failed to load ' + url)); };
                document.head.appendChild(el);
            });
        }

        async function _loadAO() {
            _ao.loading = true;
            try {
                for (const [path, sri] of _AO_SCRIPTS) await _loadScript(_AO_CDN + path, sri);
                const size = renderer.getSize(new THREE.Vector2());
                // AO is blurred anyway, so it runs at CSS-pixel size even on HiDPI screens.
                const k = _ao.reduced ? 0.5 : 1;
                const pass = new THREE.SSAOPass(scene, camera, Math.round(size.x * k), Math.round(size.y * k));
                // 16-bit depth is far too coarse with a 1 mm near plane (≈140 mm steps at 3 m).
                pass.normalRenderTarget.depthTexture.type = THREE.UnsignedIntType;
                // Empty background (depth at the far plane) gets no shading.
                pass.ssaoMaterial.fragmentShader = pass.ssaoMaterial.fragmentShader.replace(
                    'float depth = getDepth( vUv );',
                    'float depth = getDepth( vUv ); if ( depth >= 1.0 ) { gl_FragColor = vec4( 1.0 ); return; }');
                // Stronger than three.js's default, closer to Revit's shading:
                // contrast on the AO term, then strength set per frame (_AO_STRENGTH).
                pass.ssaoMaterial.fragmentShader = pass.ssaoMaterial.fragmentShader
                    .replace('uniform float maxDistance;', 'uniform float maxDistance;\nuniform float aoStrength;')
                    .replace('gl_FragColor = vec4( vec3( 1.0 - occlusion ), 1.0 );',
                             'gl_FragColor = vec4( vec3( pow( 1.0 - occlusion, aoStrength ) ), 1.0 );');
                pass.ssaoMaterial.uniforms.aoStrength = { value: _AO_STRENGTH };
                pass.ssaoMaterial.needsUpdate = true;
                pass.kernelRadius = 140;         // mm
                pass.minDistance = 0.02 / 50000; // fractions of the camera's depth range
                pass.maxDistance = 400 / 50000;
                _ao.pass = pass;
                markViewDirty();
            } catch (err) {
                console.warn('Ambient occlusion unavailable:', err);
                _ao.failed = true;
            }
            _ao.loading = false;
            _updateAOButton();
        }

        // shaded=true draws the AO frame: the full-resolution scene, then the AO
        // term multiplied over it. Overlays (dimensions, measuring) go on top unshaded.
        function renderFrame(shaded) {
            renderer.render(scene, camera);
            if (shaded && _ao.pass) {
                const p = _ao.pass;
                const u = p.ssaoMaterial.uniforms;
                u.cameraProjectionMatrix.value.copy(camera.projectionMatrix);
                u.cameraInverseProjectionMatrix.value.copy(camera.projectionMatrixInverse);
                u.kernelRadius.value = p.kernelRadius;
                u.minDistance.value = p.minDistance;
                u.maxDistance.value = p.maxDistance;
                p.overrideVisibility();
                p.renderOverride(renderer, p.normalMaterial, p.normalRenderTarget, 0x7777ff, 1.0);
                p.restoreVisibility();
                // clear to white (no shading) so empty background isn't darkened
                p.renderPass(renderer, p.ssaoMaterial, p.ssaoRenderTarget, 0xffffff, 1.0);
                p.renderPass(renderer, p.blurMaterial, p.blurRenderTarget, 0xffffff, 1.0);
                p.copyMaterial.uniforms.tDiffuse.value = p.blurRenderTarget.texture;
                p.copyMaterial.blending = THREE.CustomBlending;
                p.renderPass(renderer, p.copyMaterial, null);
            }
            const auto = renderer.autoClear;
            renderer.autoClear = false;
            renderer.render(overlayScene, camera);
            renderer.autoClear = auto;
        }

        function toggleAO() {
            _ao.wanted = !_ao.wanted;
            try { localStorage.setItem('stairsmith_ao', _ao.wanted ? 'on' : 'off'); } catch (e) {}
            if (_ao.wanted) _setAOMode('full');    // turning it back on gives live AO a fresh try
            _ao.lastSig = '';
            markViewDirty();
            _updateAOButton();
        }

        function _updateAOButton() {
            const b = document.getElementById('ao-btn');
            if (!b) return;
            const on = _ao.wanted && !_ao.failed;
            b.classList.toggle('active', on);
            b.setAttribute('aria-pressed', on ? 'true' : 'false');
            b.disabled = _ao.failed;
            b.title = _ao.failed ? 'Ambient occlusion is not available on this device'
                                 : 'Ambient occlusion shading (' + (on ? 'on' : 'off') + ')';
        }

        function resetCamera() {
            camera.position.set(2000, 2000, 2000);
            controls.target.set(400, 1000, -500);
            controls.update();
        }

        // ─── SHARE WIDGET ───
        let _shareImageDataUrl = null;

        async function openShareModal() {
            const btn = event.currentTarget;
            const origText = btn.innerHTML;
            btn.innerHTML = 'Capturing…';
            btn.disabled = true;
            try {
                // Force a fresh render then grab the WebGL frame directly.
                // html2canvas cannot read WebGL buffers, so we use the renderer's
                // own toDataURL which is always reliable.
                renderFrame(aoActive());
                _shareImageDataUrl = renderer.domElement.toDataURL('image/png');
                _ao.lastSig = '';
                document.getElementById('share-preview').src = _shareImageDataUrl;

                const base = 'Check out this staircase I designed with StairSmith! 🪜 Generate your own at';
                document.getElementById('share-text').value = base + ' ' + window.location.href;

                document.getElementById('share-modal').classList.add('open');
            } catch (err) {
                console.error('Share capture failed:', err);
                alert('Could not capture screenshot. Please try again.');
            } finally {
                btn.innerHTML = origText;
                btn.disabled = false;
            }
        }

        function closeShareModal() {
            document.getElementById('share-modal').classList.remove('open');
            _shareImageDataUrl = null;
            document.getElementById('share-preview').src = '';
        }

        function downloadShareImage() {
            if (!_shareImageDataUrl) return;
            const a = document.createElement('a');
            a.href = _shareImageDataUrl;
            a.download = 'stairsmith-staircase.png';
            a.click();
        }

        function _getShareParts() {
            const text = document.getElementById('share-text').value.trim();
            const tagsRaw = document.getElementById('share-tags').value;
            // Strip # and spaces, join with comma for Twitter; space-separate for display
            const tags = tagsRaw.replace(/#/g, '').trim().replace(/\s+/g, ',');
            const url  = window.location.href;
            return { text, tags, url };
        }

        function shareToX() {
            const { text, tags, url } = _getShareParts();
            const params = new URLSearchParams({ text: text, hashtags: tags, url });
            window.open('https://twitter.com/intent/tweet?' + params, '_blank',
                'width=600,height=420,noopener,noreferrer');
        }

        function shareToFacebook() {
            const { text, url } = _getShareParts();
            const params = new URLSearchParams({ u: url, quote: text });
            window.open('https://www.facebook.com/sharer/sharer.php?' + params, '_blank',
                'width=600,height=460,noopener,noreferrer');
        }

        function shareToLinkedIn() {
            const { url } = _getShareParts();
            const params = new URLSearchParams({ url });
            window.open('https://www.linkedin.com/sharing/share-offsite/?' + params, '_blank',
                'width=600,height=500,noopener,noreferrer');
        }

        // Close on backdrop click
        document.addEventListener('DOMContentLoaded', () => {
            document.getElementById('share-modal').addEventListener('click', function(e) {
                if (e.target === this) closeShareModal();
            });
        });

        // ─── SETUP WIZARD ───
        // Steps, fields and diagrams come from stair_wizard.py and
        // stair_diagrams.py. The wizard edits the sidebar controls directly
        // (firing their own handlers), so the two always hold the same values.
        let _wizardOpen = false;
        let _wizardSteps = [];
        let _wizardStepId = null;
        let _wizardVisited = new Set();
        let _wizardDiagramTimer = null;
        let _sidebarDefaults = null;
        const _WIZARD_INERT = ['panel', 'viewport', 'hamburger-btn', 'mobile-measure-btn'];

        function _captureSidebarDefaults() {
            const panel = document.getElementById('panel');
            _sidebarDefaults = {
                values: Array.from(panel.querySelectorAll('input[id], select[id]')).map(el => [el, el.value]),
                // the units choice is a viewing preference, not part of the stair: leave it alone
                active: Array.from(panel.querySelectorAll('.turn-btn, #mirror-btn'))
                    .filter(el => !el.closest('#units-toggle'))
                    .map(el => [el, el.classList.contains('active')]),
            };
        }

        function _restoreSidebarDefaults() {
            _sidebarDefaults.values.forEach(([el, v]) => { el.value = v; });
            _sidebarDefaults.active.forEach(([el, on]) => el.classList.toggle('active', on));
            document.getElementById('staircase_type').value = 'straight';
            onTypeChange();
            updateDerived();
            updatePreview();
        }

        // Synchronous so a call can never pick up another call's params.
        function _wizardPy(code, extra) {
            pyodide.globals.set('_wz_params', JSON.stringify(getParams()));
            pyodide.globals.set('_wz_extra', extra === undefined ? '' : extra);
            return pyodide.runPython('import json as _json\n' + code);
        }

        function _wizardLoadSteps() {
            _wizardSteps = JSON.parse(_wizardPy(`
from stair_wizard import steps_for_ui as _sfu
from stair_diagrams import available_diagrams as _ad
_json.dumps(_sfu(_json.loads(_wz_params), _ad()))
`));
            const ids = new Set(_wizardSteps.map(s => s.id));
            _wizardVisited = new Set([..._wizardVisited].filter(id => ids.has(id)));
            if (!ids.has(_wizardStepId)) _wizardStepId = _wizardSteps[0].id;
            _wizardVisited.add(_wizardStepId);
        }

        function _wizardIndex() {
            return _wizardSteps.findIndex(s => s.id === _wizardStepId);
        }

        // initial=true on page load: apply the wizard's start values (corners as
        // flat landings). From the sidebar button it opens on the current settings.
        function openWizard(initial) {
            if (!window.pyodideReady || _wizardOpen) return;
            _wizardStepId = null;
            _wizardVisited = new Set();
            try {
                if (initial === true) {
                    const start = JSON.parse(_wizardPy(`
from stair_wizard import wizard_start_values as _wsv
_json.dumps(_wsv())
`));
                    Object.entries(start).forEach(([k, v]) => _wizardApplyToggle(k, v));
                }
                _wizardLoadSteps();
            } catch (err) {
                console.error('Wizard failed to load:', err);
                return;
            }
            _wizardOpen = true;
            if (controls) controls.enabled = false;
            _WIZARD_INERT.forEach(id => { const el = document.getElementById(id); if (el) el.inert = true; });
            document.querySelector('.corner-stack').inert = true;
            document.getElementById('wizard-overlay').classList.add('open');
            _renderWizard();
            document.getElementById('wizard-next').focus();
        }

        // reset=true is the X button and Escape: back to the default straight run.
        function closeWizard(reset) {
            if (!_wizardOpen) return;
            _wizardOpen = false;
            clearTimeout(_wizardDiagramTimer);
            document.getElementById('wizard-overlay').classList.remove('open');
            if (controls) controls.enabled = true;
            _WIZARD_INERT.forEach(id => { const el = document.getElementById(id); if (el) el.inert = false; });
            document.querySelector('.corner-stack').inert = false;
            if (reset) _restoreSidebarDefaults();
        }

        document.addEventListener('keydown', (e) => {
            if (_wizardOpen && e.key === 'Escape') {
                e.preventDefault();
                closeWizard(true);
            }
        });

        function _renderWizard() {
            const idx = _wizardIndex();
            const step = _wizardSteps[idx];
            const type = document.getElementById('staircase_type').value;
            document.getElementById('wizard-title').textContent = step.title;
            document.getElementById('wizard-subtitle').textContent =
                (step.subtitle_by_type && step.subtitle_by_type[type]) || step.subtitle || '';
            _renderWizardDots(idx);
            _renderWizardFields(step);
            document.getElementById('wizard-back').hidden = (idx === 0);
            document.getElementById('wizard-next').textContent = (idx === _wizardSteps.length - 1) ? 'Finish' : 'Next';
            _renderWizardLive();
        }

        function _renderWizardDots(idx) {
            const box = document.getElementById('wizard-dots');
            box.innerHTML = '';
            _wizardSteps.forEach((s, i) => {
                const dot = document.createElement('button');
                dot.type = 'button';
                dot.className = 'wizard-dot';
                const visited = _wizardVisited.has(s.id);
                if (i === idx) dot.classList.add('current');
                else if (visited) dot.classList.add('visited');
                dot.title = (i + 1) + '. ' + s.title;
                dot.setAttribute('aria-label', 'Step ' + (i + 1) + ': ' + s.title);
                if (i === idx) dot.setAttribute('aria-current', 'step');
                dot.disabled = !visited || i === idx;
                dot.onclick = () => _wizardGo(i);
                box.appendChild(dot);
            });
            const count = document.createElement('span');
            count.className = 'wizard-count';
            count.textContent = 'Step ' + (idx + 1) + ' of ' + _wizardSteps.length;
            box.appendChild(count);
        }

        function _renderWizardFields(step) {
            const box = document.getElementById('wizard-fields');
            box.innerHTML = '';
            const params = getParams();
            const applies = item => !item.show_for_types || item.show_for_types.includes(params.staircase_type);
            (step.toggles || []).filter(applies).forEach(t => box.appendChild(_wizardToggle(t, params[t.param])));
            (step.fields || []).filter(applies).forEach(f => box.appendChild(_wizardNumber(f)));
            (step.widgets || []).filter(applies).forEach(w => {
                if (w.id === 'flight_distribution') box.appendChild(_wizardFlightDist(w));
            });
            if (step.ref_values) {
                const refs = document.createElement('div');
                refs.className = 'wizard-ref-values';
                refs.id = 'wizard-refs';
                box.appendChild(refs);
            }
        }

        function _wizardToggle(t, current) {
            const group = document.createElement('div');
            group.className = 'wizard-toggle-group';
            const label = document.createElement('div');
            label.className = 'wizard-toggle-label';
            label.textContent = t.label;
            group.appendChild(label);
            const row = document.createElement('div');
            row.className = 'wizard-toggle-row';
            row.setAttribute('role', 'group');
            row.setAttribute('aria-label', t.label);
            t.options.forEach(opt => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'wizard-toggle-btn' + (opt.value === current ? ' active' : '');
                btn.setAttribute('aria-pressed', opt.value === current ? 'true' : 'false');
                btn.textContent = opt.label;
                btn.onclick = () => _wizardSetToggle(t.param, opt.value);
                row.appendChild(btn);
            });
            group.appendChild(row);
            return group;
        }

        // Set a toggle by pressing the sidebar's own control, so its handler runs
        // exactly as if clicked there. Returns false if nothing changed.
        function _wizardApplyToggle(param, value) {
            if (param === 'staircase_type') {
                const sel = document.getElementById('staircase_type');
                if (sel.value === value) return false;
                sel.value = value;
                sel.dispatchEvent(new Event('change'));
                return true;
            }
            if (param === 'turn1_direction') {
                const btn = document.getElementById('mirror-btn');
                if (btn.classList.contains('active') === (value === 'right')) return false;
                btn.click();
                return true;
            }
            const groups = {
                turn1_enabled: 'turn1-toggle', turn2_enabled: 'turn2-toggle',
                left_condition: 'left-side-toggle', right_condition: 'right-side-toggle',
            };
            if (!groups[param]) {
                console.warn('Wizard: no sidebar control for', param);
                return false;
            }
            let dataValue = value;
            if (param === 'turn1_enabled' || param === 'turn2_enabled') {
                dataValue = (value === true || value === 'true') ? 'winder' : 'landing';
            }
            const btn = document.querySelector('#' + groups[param] + ' .turn-btn[data-value="' + dataValue + '"]');
            if (!btn || btn.classList.contains('active')) return false;
            btn.click();
            return true;
        }

        function _wizardSetToggle(param, value) {
            if (!_wizardApplyToggle(param, value)) return;
            _wizardLoadSteps();   // a type or corner change can add or remove steps
            _renderWizard();
        }

        // Treads per flight as built, moved with the sidebar's transferStep().
        function _wizardFlightDist(w) {
            const wrap = document.createElement('div');
            wrap.className = 'wizard-dist';
            const label = document.createElement('div');
            label.className = 'wizard-toggle-label';
            label.textContent = w.label;
            wrap.appendChild(label);
            const track = document.createElement('div');
            track.className = 'wizard-dist-track';
            track.id = 'wizard-dist-track';
            wrap.appendChild(track);
            return wrap;
        }

        function _renderWizardFlightDist() {
            const track = document.getElementById('wizard-dist-track');
            if (!track) return;
            const counts = JSON.parse(_wizardPy(`
from stair_plan import flight_tread_counts as _ftc
_json.dumps(_ftc(_json.loads(_wz_params)))
`));
            const n = document.getElementById('staircase_type').value === 'double_winder' ? 3 : 2;
            track.innerHTML = '';
            for (let k = 1; k <= n; k++) {
                const f = document.createElement('div');
                f.className = 'wizard-dist-flight';
                const strong = document.createElement('strong');
                strong.textContent = counts[k] || 0;
                const span = document.createElement('span');
                span.textContent = 'Flight ' + k;
                f.appendChild(strong);
                f.appendChild(span);
                track.appendChild(f);
                if (k < n) {
                    const arrows = document.createElement('div');
                    arrows.className = 'wizard-dist-arrows';
                    [[k + 1, k, '◀'], [k, k + 1, '▶']].forEach(([from, to, glyph]) => {
                        const b = document.createElement('button');
                        b.type = 'button';
                        b.className = 'wizard-dist-btn';
                        b.textContent = glyph;
                        b.setAttribute('aria-label', 'Move a tread from flight ' + from + ' to flight ' + to);
                        const side = document.getElementById('btn-f' + from + '-to-f' + to);
                        b.disabled = !!(side && side.disabled);
                        b.onclick = () => {
                            transferStep(from, to);
                            _renderWizardLive();
                        };
                        arrows.appendChild(b);
                    });
                    track.appendChild(arrows);
                }
            }
        }

        function _wizardNumber(f) {
            const src = document.getElementById(f.param);
            const row = document.createElement('div');
            row.className = 'wizard-field-row';
            const id = 'wiz-' + f.param;
            const lbl = document.createElement('label');
            lbl.htmlFor = id;
            lbl.textContent = f.label + ' ';
            if (f.unit) {
                const u = document.createElement('span');
                u.className = 'wiz-unit';
                u.textContent = f.unit;
                lbl.appendChild(u);
            }
            const input = document.createElement('input');
            input.type = 'number';
            input.id = id;
            input.min = f.min;
            input.max = f.max;
            input.step = f.step;
            input.value = src.value;
            // Apply as you type once the value is complete and in range;
            // clamp whatever is left when the field is committed.
            input.addEventListener('input', () => {
                const v = parseFloat(input.value);
                if (!isNaN(v) && v >= f.min && v <= f.max) _wizardApplyNumber(f.param, v);
            });
            input.addEventListener('change', () => {
                let v = parseFloat(input.value);
                if (isNaN(v)) v = parseFloat(src.value);
                v = Math.min(f.max, Math.max(f.min, v));
                input.value = v;
                _wizardApplyNumber(f.param, v);
            });
            row.appendChild(lbl);
            row.appendChild(input);
            return row;
        }

        function _wizardApplyNumber(param, v) {
            const src = document.getElementById(param);
            if (parseFloat(src.value) === v) return;
            src.value = v;
            src.dispatchEvent(new Event('input'));
            src.dispatchEvent(new Event('change'));
            clearTimeout(_wizardDiagramTimer);
            _wizardDiagramTimer = setTimeout(_renderWizardLive, 60);
        }

        // Diagram and reference values, redrawn from the current parameters.
        function _renderWizardLive() {
            if (!_wizardOpen) return;
            const step = _wizardSteps[_wizardIndex()];
            const box = document.getElementById('wizard-diagram');
            try {
                box.innerHTML = _wizardPy(`
from stair_diagrams import get_diagram as _gd
_gd(_wz_extra, _json.loads(_wz_params))
`, step.diagram);
                box.querySelectorAll('[data-param]').forEach(el => {
                    el.addEventListener('click', () => _wizardSetToggle(el.dataset.param, el.dataset.value));
                });
                const refs = document.getElementById('wizard-refs');
                if (refs) {
                    const r = JSON.parse(_wizardPy(`
from stair_wizard import compute_ref_values as _crv
_json.dumps(_crv(_json.loads(_wz_params)))
`));
                    refs.innerHTML = 'Rise <b>' + _esc(r.rise) + ' mm</b> &middot; Treads <b>' + _esc(r.treads) +
                        '</b> &middot; Pitch <b>' + _esc(r.pitch) + '&deg;</b><span>For information only.</span>';
                }
                _renderWizardFlightDist();
            } catch (err) {
                console.error('Wizard diagram error:', err);
            }
        }

        function wizardNext() {
            const idx = _wizardIndex();
            if (idx < _wizardSteps.length - 1) _wizardGo(idx + 1);
            else closeWizard(false);
        }

        function wizardBack() {
            const idx = _wizardIndex();
            if (idx > 0) _wizardGo(idx - 1);
        }

        function _wizardGo(i) {
            _wizardStepId = _wizardSteps[i].id;
            _wizardVisited.add(_wizardStepId);
            _renderWizard();
        }

        // ─── FLIGHT DISTRIBUTION ───
        let flightDist = { f1: 0, f2: 0, f3: 0 };

        function getStraightTreads() {
            const type = document.getElementById('staircase_type').value;
            const numTreads = parseInt(document.getElementById('num_risers').value) - 1;
            // Each corner takes 3 winder levels or 1 flat-landing level.
            const corner = id => isTurnWinder(id) ? 3 : 1;
            if (type === 'single_winder') {
                return Math.max(0, numTreads - corner('turn1-toggle'));
            } else if (type === 'double_winder') {
                return Math.max(0, numTreads - corner('turn1-toggle') - corner('turn2-toggle'));
            } else if (type === 'half_landing') {
                return Math.max(0, numTreads - 1);   // the landing takes one tread level
            }
            return numTreads;
        }

        function redistributeFlights() {
            const type = document.getElementById('staircase_type').value;
            const st = getStraightTreads();
            if (type === 'single_winder') {
                flightDist.f1 = Math.floor(st / 2);
                flightDist.f2 = st - flightDist.f1;
                flightDist.f3 = 0;
            } else if (type === 'double_winder') {
                flightDist.f1 = Math.floor(st / 3);
                flightDist.f2 = Math.floor(st / 3);
                flightDist.f3 = st - flightDist.f1 - flightDist.f2;
                if (flightDist.f2 < 1 && st > 0) {
                    flightDist.f2 = 1;
                    const rem = st - 1;
                    flightDist.f1 = Math.floor(rem / 2);
                    flightDist.f3 = rem - flightDist.f1;
                }
            } else if (type === 'half_landing') {
                // Two flights: lower (F1) + upper (F2). The half-landing takes
                // one rise and sits ~halfway. F2 maps to the geometry flight 3.
                flightDist.f1 = Math.floor(st / 2);
                flightDist.f2 = st - flightDist.f1;
                flightDist.f3 = 0;
            } else if (isYType(type)) {
                flightDist.f1 = Math.floor(st / 2);
                flightDist.f2 = st - flightDist.f1;
                flightDist.f3 = 0;
            } else {
                flightDist.f1 = st;
                flightDist.f2 = 0;
                flightDist.f3 = 0;
            }
            updateFlightDistUI();
        }

        function ensureFlightDistValid() {
            const st = getStraightTreads();
            const type = document.getElementById('staircase_type').value;
            let total;
            if (type === 'double_winder') {
                total = flightDist.f1 + flightDist.f2 + flightDist.f3;
            } else {
                total = flightDist.f1 + flightDist.f2;
            }
            if (total !== st) {
                redistributeFlights();
            } else {
                updateFlightDistUI();
            }
        }

        // Fewest real treads each flight may have (a landing is not a tread).
        function flightMinimums(type) {
            if (isYType(type)) return { f1: 1, f2: 1, f3: 0 };
            if (type === 'double_winder') {
                // U-shape: the middle flight keeps at least one tread so the two
                // corner newels don't clash, and the top flight keeps one when it
                // leaves a flat landing.
                return { f1: 0, f2: 1, f3: isTurnWinder('turn2-toggle') ? 0 : 1 };
            }
            if (type === 'half_landing') {
                // Each flight keeps at least 2 treads so the landing stays roughly central.
                return { f1: 2, f2: 2, f3: 0 };
            }
            // L-shape: either flight may be empty (e.g. winders or a landing straight to the floor).
            return { f1: 0, f2: 0, f3: 0 };
        }

        function transferStep(fromFlight, toFlight) {
            const type = document.getElementById('staircase_type').value;

            const mins = flightMinimums(type);
            const fromKey = 'f' + fromFlight;
            const toKey = 'f' + toFlight;
            if (flightDist[fromKey] > mins[fromKey]) {
                flightDist[fromKey]--;
                flightDist[toKey]++;
                updateFlightDistUI();
                updatePreview();
            }
        }

        function updateFlightDistUI() {
            const type = document.getElementById('staircase_type').value;
            const section = document.getElementById('flight-dist-section');
            const heading = document.getElementById('flight-dist-heading');
            if (type === 'straight' || isYType(type)) {
                section.style.display = 'none';
                heading.style.display = 'none';
                return;
            }
            section.style.display = 'block';
            heading.style.display = 'block';
            document.getElementById('dist-f3-group').style.display =
                (type === 'double_winder') ? 'flex' : 'none';

            document.getElementById('dist-f1').textContent = flightDist.f1;
            document.getElementById('dist-f2').textContent = flightDist.f2;
            document.getElementById('dist-f3').textContent = flightDist.f3;

            const mins = flightMinimums(type);

            // F1 ↔ F2 buttons
            document.getElementById('btn-f1-to-f2').disabled = (flightDist.f1 <= mins.f1);
            document.getElementById('btn-f2-to-f1').disabled = (flightDist.f2 <= mins.f2);
            if (type === 'double_winder') {
                // F2 ↔ F3 buttons
                document.getElementById('btn-f2-to-f3').disabled = (flightDist.f2 <= mins.f2);
                document.getElementById('btn-f3-to-f2').disabled = (flightDist.f3 <= mins.f3);
            }
        }

        // ─── PARAMETER GATHERING ───
        function getParams() {
            var yType = isYType(document.getElementById('staircase_type').value);
            return {
                floor_to_floor: parseFloat(document.getElementById('floor_to_floor').value),
                stair_width: parseFloat(document.getElementById('stair_width').value),
                num_risers: parseInt(document.getElementById('num_risers').value),
                going: parseFloat(document.getElementById('going').value),
                tread_thickness: parseFloat(document.getElementById('tread_thickness').value),
                riser_thickness: parseFloat(document.getElementById('riser_thickness').value),
                nosing: parseFloat(document.getElementById('nosing').value),
                threshold_depth: parseFloat(document.getElementById('threshold_depth').value),
                staircase_type: document.getElementById('staircase_type').value,
                turn1_direction: document.getElementById('mirror-btn').classList.contains('active') ? 'right' : 'left',
                turn1_enabled: isTurnWinder('turn1-toggle'),
                turn2_direction: document.getElementById('mirror-btn').classList.contains('active') ? 'right' : 'left',
                turn2_enabled: isTurnWinder('turn2-toggle'),
                newel_size: parseFloat(document.getElementById('newel_size').value),
                half_landing: isHalfLanding(),
                newel_to_newel: computeNewelToNewel(),
                winder_x: parseFloat(document.getElementById('winder_x').value),
                winder_y: parseFloat(document.getElementById('winder_y').value),
                flight1_steps: yType ? -1 : flightDist.f1,
                // Half-landing has no middle flight; the upper flight (UI F2) maps
                // to the geometry's flight 3. Y-types auto-split in the engine.
                flight2_steps: yType ? -1 : (isHalfLanding() ? 0 : flightDist.f2),
                flight3_steps: yType ? -1 : (isHalfLanding() ? flightDist.f2 : flightDist.f3),
                handrail_width: parseFloat(document.getElementById('handrail_width').value),
                handrail_height: parseFloat(document.getElementById('handrail_height').value),
                handrail_rise: parseFloat(document.getElementById('handrail_rise').value),
                baserail_width: parseFloat(document.getElementById('baserail_width').value),
                baserail_height: parseFloat(document.getElementById('baserail_height').value),
                spindle_width: parseFloat(document.getElementById('spindle_width').value),
                left_condition: getSideCondition('left-side-toggle'),
                right_condition: getSideCondition('right-side-toggle'),
            };
        }

        // ─── UNITS (mm / feet and inches) ───
        // The model always works in mm. In ft-in mode each length field shows a
        // text box that reads and writes the hidden mm input, so every existing
        // handler keeps working unchanged.
        const LENGTH_INPUTS = ['floor_to_floor', 'stair_width', 'going', 'tread_thickness', 'riser_thickness',
            'nosing', 'threshold_depth', 'winder_x', 'winder_y', 'newel_size', 'handrail_width',
            'handrail_height', 'handrail_rise', 'spindle_width', 'baserail_width', 'baserail_height',
            'landing_oversize'];
        let _units = 'mm';
        try { if (localStorage.getItem('stairsmith_units') === 'imperial') _units = 'imperial'; } catch (e) {}

        function _gcd(a, b) { return b ? _gcd(b, a % b) : a; }

        // Feet and inches to the nearest 1/16", e.g. 2700 → 8′ 10 5/16″, 304.8 → 1′ 0″.
        function formatFtIn(mm) {
            mm = Number(mm);
            if (arguments[0] === '' || !Number.isFinite(mm)) return '';
            const neg = mm < 0;
            let sixteenths = Math.round(Math.abs(mm) / 25.4 * 16);
            const feet = Math.floor(sixteenths / 192);
            sixteenths -= feet * 192;
            const whole = Math.floor(sixteenths / 16);
            const frac = sixteenths % 16;
            let inches = String(whole);
            if (frac) {
                const g = _gcd(frac, 16);
                // "1′ 0 1/16″" rather than the easily misread "1′ 1/16″"
                inches = (whole || feet ? whole + ' ' : '') + (frac / g) + '/' + (16 / g);
            }
            return (neg ? '-' : '') + (feet ? feet + '\u2032 ' + inches + '\u2033' : inches + '\u2033');
        }

        // A length for display in the current units; dp = decimals in mm mode.
        function fmtLen(mm, dp) {
            if (_units === 'imperial') return formatFtIn(mm);
            return (+mm).toFixed(dp || 0) + ' mm';
        }
        // Escape dynamic values before they go into innerHTML. Current callers
        // pass computed numbers/lengths (no HTML), so this is defence-in-depth.
        function _esc(s) {
            return String(s).replace(/[&<>"']/g, function (c) {
                return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
            });
        }

        // Reads 8' 10 1/2", 8'-10 1/2", 8' 10-1/2", 8ft10in, 8 feet 10 inches, 106.5", 106 1/2,
        // 10'' (two apostrophes), .5", 1.5', 2700mm, 270cm, 2.7m. Returns mm, or NaN if unreadable.
        function parseLength(text) {
            if (text === null || text === undefined) return NaN;
            const N = '(\\d+(?:\\.\\d+)?|\\.\\d+)';
            let s = String(text).trim().toLowerCase()
                .replace(/[\u2032\u2019\u00b4`]/g, "'").replace(/[\u2033\u201c\u201d]/g, '"').replace(/''/g, '"');
            let m = s.match(new RegExp('^' + N + '\\s*(mm|cm|m)$'));
            if (m) return _finiteOrNaN(parseFloat(m[1]) * { mm: 1, cm: 10, m: 1000 }[m[2]]);
            s = s.replace(/\s*(feet|foot|ft)(?![a-z])\.?/g, "'").replace(/\s*(inches|inch|in)(?![a-z])\.?/g, '"');
            // architectural hyphens: 5'-6" (feet-inches) and 6-1/2" (inches-fraction)
            s = s.replace(/'\s*-\s*/, "' ").replace(/(\d)\s*-\s*(\d+\s*\/)/g, '$1 $2');
            m = s.match(new RegExp('^(?:' + N + "\\s*')?\\s*(?:" + N + '(?![\\d.]|\\s*\\/))?\\s*(?:(\\d+)\\s*\\/\\s*(\\d+))?\\s*"?$'));
            if (!m || (m[1] === undefined && m[2] === undefined && m[3] === undefined)) return NaN;
            const feet = m[1] ? parseFloat(m[1]) : 0;
            let inches = m[2] ? parseFloat(m[2]) : 0;
            if (m[3] !== undefined) {
                if (+m[4] === 0) return NaN;
                inches += parseFloat(m[3]) / parseFloat(m[4]);
            }
            return _finiteOrNaN((feet * 12 + inches) * 25.4);
        }

        function _finiteOrNaN(v) { return Number.isFinite(v) ? v : NaN; }

        function _unitSpan(input) {
            const field = input.closest('.field') || input.parentElement;
            return field ? field.querySelector('.unit') : null;
        }

        function _ensureProxy(input) {
            if (input._unitProxy) return input._unitProxy;
            const proxy = document.createElement('input');
            proxy.type = 'text';
            proxy.className = 'unit-proxy';
            proxy.inputMode = 'text';
            proxy.autocomplete = 'off';
            proxy.setAttribute('aria-label', (input.closest('.field, .section').querySelector('label') || {}).textContent || input.id);
            const cs = getComputedStyle(input);
            ['width', 'padding', 'background', 'border', 'color', 'borderRadius', 'fontSize', 'boxSizing']
                .forEach(k => { proxy.style[k] = cs[k]; });
            proxy.addEventListener('focus', () => proxy.select());
            proxy.addEventListener('keydown', e => { if (e.key === 'Enter') proxy.blur(); });
            proxy.addEventListener('change', () => {
                const current = parseFloat(input.value);
                const text = proxy.value.trim();
                // re-entering what is shown must not nudge the value by the 1/16" rounding
                const mm = parseLength(text);
                if (text === formatFtIn(current) || (!isNaN(mm) && formatFtIn(mm) === formatFtIn(current))) {
                    proxy.value = formatFtIn(current);
                    return;
                }
                const lo = input.min === '' ? -Infinity : +input.min;
                const hi = input.max === '' ? Infinity : +input.max;
                if (isNaN(mm) || mm < lo - 0.05 || mm > hi + 0.05) {
                    // refuse rather than guess: 2700 typed in ft-in mode is 2700 inches, not mm
                    _flagProxy(proxy, isNaN(mm)
                        ? 'Not a length I can read. Try 8\' 10 1/2" or 2700mm.'
                        : 'Must be between ' + formatFtIn(lo) + ' and ' + formatFtIn(hi) +
                          (isFinite(hi) ? ' (' + Math.round(lo) + '–' + Math.round(hi) + ' mm)' : ''));
                    proxy.value = formatFtIn(current);
                    return;
                }
                input.value = Math.round(Math.min(hi, Math.max(lo, mm)) * 10) / 10;
                input.dispatchEvent(new Event('input'));
                input.dispatchEvent(new Event('change'));
                proxy.value = formatFtIn(parseFloat(input.value));
            });
            input.insertAdjacentElement('afterend', proxy);
            input._unitProxy = proxy;
            return proxy;
        }

        function _flagProxy(proxy, message) {
            proxy.classList.add('unit-proxy-invalid');
            proxy.title = message;
            proxy.setAttribute('aria-invalid', 'true');
            const tip = proxy._tip || (proxy._tip = document.createElement('div'));
            tip.className = 'unit-proxy-tip';
            tip.setAttribute('role', 'alert');
            tip.textContent = message;
            proxy.insertAdjacentElement('afterend', tip);
            clearTimeout(proxy._flagTimer);
            proxy._flagTimer = setTimeout(() => {
                proxy.classList.remove('unit-proxy-invalid');
                proxy.removeAttribute('aria-invalid');
                proxy.title = '';
                tip.remove();
            }, 3500);
        }

        function refreshUnitProxies() {
            if (_units !== 'imperial') return;
            LENGTH_INPUTS.forEach(id => {
                const input = document.getElementById(id);
                const proxy = input && input._unitProxy;
                if (proxy && document.activeElement !== proxy) proxy.value = formatFtIn(parseFloat(input.value));
            });
        }

        function setUnits(units) {
            _units = units === 'imperial' ? 'imperial' : 'mm';
            try { localStorage.setItem('stairsmith_units', _units); } catch (e) {}
            LENGTH_INPUTS.forEach(id => {
                const input = document.getElementById(id);
                if (!input) return;
                const span = _unitSpan(input);
                if (span) {
                    if (span.dataset.mmText === undefined) span.dataset.mmText = span.textContent;
                    span.textContent = _units === 'imperial'
                        ? span.dataset.mmText.replace(/^mm/, 'ft-in') : span.dataset.mmText;
                }
                if (_units === 'imperial') {
                    _ensureProxy(input).style.display = '';
                    input.style.display = 'none';
                } else {
                    input.style.display = '';
                    if (input._unitProxy) input._unitProxy.style.display = 'none';
                }
            });
            document.querySelectorAll('#units-toggle .turn-btn').forEach(b => {
                const on = b.dataset.value === _units;
                b.classList.toggle('active', on);
                b.setAttribute('aria-pressed', on ? 'true' : 'false');
            });
            refreshUnitProxies();
            updateDerived();
            if (isHalfLanding()) updateHalfLandingDerived();
            if (_lastDims) renderDimensions(_lastDims);
        }

        // 3D dimension labels start with a mm figure ("900 O/A ..."); show it in the current units.
        function unitLabel(label) {
            if (_units !== 'imperial') return label;
            return String(label).replace(/^(\d+(?:\.\d+)?)/, (_, n) => formatFtIn(parseFloat(n)));
        }

        function updateDerived() {
            const ftf = parseFloat(document.getElementById('floor_to_floor').value);
            const risers = parseInt(document.getElementById('num_risers').value);
            const going = parseFloat(document.getElementById('going').value);
            const rise = ftf / risers;
            const pitch = Math.atan2(rise, going) * 180 / Math.PI;
            const treads = risers - 1;
            const totalGoing = treads * going;

            // Dimension overlay
            document.getElementById('dim-rise').textContent = fmtLen(rise, 1);
            document.getElementById('dim-going').textContent = fmtLen(going);
            document.getElementById('dim-height').textContent = fmtLen(ftf);
            document.getElementById('dim-width').textContent = fmtLen(parseFloat(document.getElementById('stair_width').value));
            refreshUnitProxies();
            document.getElementById('dim-pitch').textContent = pitch.toFixed(1) + '\u00B0';

            // Revalidate flight distribution when risers change
            ensureFlightDistValid();
        }

        function onTypeChange() {
            const type = document.getElementById('staircase_type').value;
            const winderOpts = document.getElementById('winder-options');
            const turn2Opts = document.getElementById('turn2-options');
            const mirrorRow = document.getElementById('mirror-toggle-row');
            const hl = (type === 'half_landing');

            // Corner toggles apply to the L/U winder stairs; the half-landing
            // has no corners to configure (both are flat, driven automatically).
            winderOpts.classList.toggle('visible', type === 'single_winder' || type === 'double_winder');
            turn2Opts.classList.toggle('visible', type === 'double_winder');
            mirrorRow.style.display = (type === 'straight' || isYType(type)) ? 'none' : 'block';

            // Half-landing set-out (landing width oversize) is its own stair type
            document.getElementById('half-landing-options').style.display = hl ? 'block' : 'none';
            if (hl) { updateHalfLandingDerived(); }

            // Update turn labels and reset flight distribution
            updateToggleState();
            redistributeFlights();
            updateYTypeButtons();
        }

        function isHalfLanding() {
            return document.getElementById('staircase_type').value === 'half_landing';
        }
        function isYType(type) {
            return type === 'y_shaped' || type === 'inverted_y';
        }
        function updateYTypeButtons() {
            var t = document.getElementById('staircase_type').value;
            var btns = document.querySelectorAll('.ytype-btn');
            for (var i = 0; i < btns.length; i++) {
                btns[i].classList.toggle('active', btns[i].dataset.type === t);
            }
        }
        // Newel-to-newel (centre-to-centre) is derived, not entered directly:
        // the natural minimum (a 50mm clear gap between newel faces) plus
        // whatever oversize the user asks for. Oversize itself only has a
        // floor of 0 — you can't go narrower than the natural minimum, but
        // there's no ceiling on how much wider you can make the landing.
        function computeNewelToNewel() {
            const ns = parseFloat(document.getElementById('newel_size').value) || 90;
            const oversize = Math.max(0, parseFloat(document.getElementById('landing_oversize').value) || 0);
            return Math.max(ns + 50 + oversize, ns + halfLandingWellGap());
        }
        // Clear gap between the corner newels: 50mm, or 100mm so a wall fits
        // between the flights when the inner side is a wall. Matches _parse().
        function halfLandingWellGap() {
            const mirrored = document.getElementById('mirror-btn').classList.contains('active');
            const inner = getSideCondition(mirrored ? 'right-side-toggle' : 'left-side-toggle');
            return (isHalfLanding() && inner === 'wall') ? 100 : 50;
        }
        function onLandingOversizeChange() {
            const input = document.getElementById('landing_oversize');
            if (parseFloat(input.value) < 0 || isNaN(parseFloat(input.value))) input.value = 0;
            updateHalfLandingDerived();
            updatePreview();
        }
        function updateHalfLandingDerived() {
            const ns = parseFloat(document.getElementById('newel_size').value) || 90;
            const ntn = computeNewelToNewel();
            const sw = parseFloat(document.getElementById('stair_width').value) || 900;
            const gap = Math.round(ntn - ns);
            const overall = Math.round(ntn + 2 * sw);   // outside-to-outside, approx
            document.getElementById('hl-derived').innerHTML =
                'Newel to newel (centre to centre): <b>' + _esc(fmtLen(ntn)) + '</b><br>' +
                'Clear gap between newels: <b>' + _esc(fmtLen(gap)) + '</b><br>' +
                'Overall width (out-to-out): <b>~' + _esc(fmtLen(overall)) + '</b>';
        }

        function selectTurn(groupId) {
            const group = document.getElementById(groupId);
            const btn = event.target;
            group.querySelectorAll('.turn-btn').forEach(b => b.classList.toggle('active', b === btn));
            updateToggleState();
            if (isHalfLanding()) updateHalfLandingDerived();
            updatePreview();
        }

        // For winder/landing corner toggles — absorbs/releases the 3 winder
        // treads into the adjacent flight so the user's distribution is preserved.
        function selectWinderTurn(groupId) {
            const group = document.getElementById(groupId);
            const btn = event.target;
            const wasWinder = isTurnWinder(groupId);
            group.querySelectorAll('.turn-btn').forEach(b => b.classList.toggle('active', b === btn));
            const isWinder = isTurnWinder(groupId);

            if (wasWinder !== isWinder) {
                const type = document.getElementById('staircase_type').value;
                // 3 winder levels become 1 landing + 2 treads, and back
                const delta = isWinder ? -2 : 2;

                if (type === 'double_winder') {
                    if (groupId === 'turn1-toggle') {
                        flightDist.f1 += delta;
                    } else {
                        flightDist.f3 += delta;
                    }
                } else if (type === 'single_winder') {
                    flightDist.f1 += delta;
                }

                // If any flight went negative, fall back to full redistribution
                if (flightDist.f1 < 0 || flightDist.f2 < 0 || flightDist.f3 < 0) {
                    redistributeFlights();
                } else {
                    updateFlightDistUI();
                }
            }

            updatePreview();
        }

        function isTurnWinder(groupId) {
            const group = document.getElementById(groupId);
            const active = group.querySelector('.turn-btn.active');
            return !active || active.dataset.value === 'winder';
        }

        function getSideCondition(groupId) {
            const active = document.getElementById(groupId).querySelector('.turn-btn.active');
            return active ? active.dataset.value : 'balustrade';
        }

        function mirrorSides() {
            const L = document.getElementById('left-side-toggle');
            const R = document.getElementById('right-side-toggle');
            const lVal = L.querySelector('.turn-btn.active').dataset.value;
            const rVal = R.querySelector('.turn-btn.active').dataset.value;
            L.querySelectorAll('.turn-btn').forEach(b => b.classList.toggle('active', b.dataset.value === rVal));
            R.querySelectorAll('.turn-btn').forEach(b => b.classList.toggle('active', b.dataset.value === lVal));
        }

        function updateToggleState() {
            ensureFlightDistValid();
        }

        // ─── 3D PREVIEW UPDATE ───
        let winderDebounceTimer = null;
        function winderInputChanged() {
            // 1-second debounce for Winder X/Y to let user finish input
            if (winderDebounceTimer) clearTimeout(winderDebounceTimer);
            winderDebounceTimer = setTimeout(updatePreview, 1000);
        }

        function updatePreview() {
            // Debounce
            if (updateTimeout) clearTimeout(updateTimeout);
            updateTimeout = setTimeout(_doUpdate, 150);
        }

        let _updateSeq = 0;
        async function _doUpdate() {
            if (!window.pyodideReady) return;
            const params = getParams();
            const seq = ++_updateSeq;
            const paramsJSON = JSON.stringify(params);
            updateDerived();
            try {
                // Pass params as a variable, never spliced into source, so the
                // value cannot break out of the literal and inject Python.
                pyodide.globals.set('_params_json', paramsJSON);
                const resultJSON = await pyodide.runPythonAsync(`
import json as _json
import math as _math
from dxf_generator import _compute_plan_dimensions as _cpd
_params = _json.loads(_params_json)
_geo = generate_preview_geometry(_params)
try:
    _dims_raw = _cpd(_geo, _params, 0, 0)
    _dim_data = []
    for _d in _dims_raw:
        _l = _math.hypot(_d["p2"][0]-_d["p1"][0], _d["p2"][1]-_d["p1"][1])
        _lbl = _d.get("label") or ("%.0f" % _l)
        _dim_data.append({"p1": list(_d["p1"]), "p2": list(_d["p2"]), "label": _lbl, "offset": _d.get("offset", 300), "norm": list(_d.get("norm", (1, 0)))})
except Exception:
    _dim_data = []
_json.dumps({"geometry": _geo, "dimensions": _dim_data})
`);
                if (seq !== _updateSeq) return;
                const result = JSON.parse(resultJSON);
                renderGeometry(result.geometry);
                renderDimensions(result.dimensions || []);
            } catch (e) {
                console.error('Preview error:', e);
            }
        }

function meshFingerprint(m) {
            // Stable content key: name + rounded geometry. Drives the
            // change animations (same idea as the stable IFC GUIDs).
            return JSON.stringify(m, function (k, v) {
                return (typeof v === 'number') ? Math.round(v * 10) / 10 : v;
            });
        }

        function buildMeshObject(m) {
            const grp = new THREE.Group();
            if (m.type === 'box') {
                const geo = new THREE.BoxGeometry(m.size[0], m.size[1], m.size[2]);
                const mat = new THREE.MeshPhongMaterial({
                    color: new THREE.Color(m.color),
                    flatShading: true,
                });
                const mesh = new THREE.Mesh(geo, mat);
                mesh.position.set(m.position[0], m.position[1], m.position[2]);
                grp.add(mesh);
                const edges = new THREE.EdgesGeometry(geo);
                const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x333355 }));
                line.position.copy(mesh.position);
                grp.add(line);
            } else if (m.type === 'winder_polygon') {
                const polyMesh = createWinderPolygonMesh(m);
                if (polyMesh) grp.add(polyMesh);
            } else if (m.type === 'stringer') {
                const strMesh = createStringerMesh(m);
                if (strMesh) grp.add(strMesh);
            } else if (m.type === 'winder' || m.type === 'winder_turn2') {
                const winderMesh = createWinderMesh(m);
                if (winderMesh) grp.add(winderMesh);
            }
            return grp.children.length ? grp : null;
        }

        // ─── CHANGE ANIMATIONS ───
        // Unchanged elements are left untouched (no flicker); removed or
        // reshaped elements tint red and fade out; new geometry fades in
        // with a brief glow; elements that merely MOVED (same shape,
        // new position - e.g. the upper flight dropping one rise) slide
        // to their new position.
        const _liveMeshes = new Map();   // name -> THREE.Group
        const _anims = [];
        const _reducedMotion = window.matchMedia &&
            window.matchMedia('(prefers-reduced-motion: reduce)').matches;

        function _collectMats(grp) {
            const mats = [];
            grp.traverse(function (o) {
                if (!o.material) return;
                (Array.isArray(o.material) ? o.material : [o.material])
                    .forEach(function (mt) { mats.push(mt); });
            });
            return mats;
        }

        function _disposeGroup(grp) {
            grp.traverse(function (o) {
                if (o.geometry) o.geometry.dispose();
                if (o.material) {
                    (Array.isArray(o.material) ? o.material : [o.material])
                        .forEach(function (mt) { mt.dispose(); });
                }
            });
        }

        function _addAnim(duration, delay, step, finish) {
            _anims.push({ t0: performance.now() + delay, duration: duration,
                          step: step, finish: finish, started: false });
        }

        function _runAnims(now) {
            for (let i = _anims.length - 1; i >= 0; i--) {
                const a = _anims[i];
                if (now < a.t0) continue;
                const k = Math.min(1, (now - a.t0) / a.duration);
                a.step(k * (2 - k));  // ease-out
                if (k >= 1) { a.finish(); _anims.splice(i, 1); }
            }
        }

        function _finishAnims() {
            while (_anims.length) {
                const a = _anims.pop();
                a.step(1);
                a.finish();
            }
        }

        function _animateOut(grp, duration) {
            const entries = _collectMats(grp).map(function (mt) {
                mt.transparent = true;
                return { m: mt, o: mt.opacity,
                         c: mt.color ? mt.color.clone() : null };
            });
            const red = new THREE.Color(0xe94560);
            _addAnim(duration || 260, 0, function (e) {
                entries.forEach(function (x) {
                    x.m.opacity = x.o * (1 - e);
                    if (x.c && x.m.color) x.m.color.lerpColors(x.c, red, Math.min(1, e * 2));
                });
            }, function () {
                staircaseGroup.remove(grp);
                _disposeGroup(grp);
            });
        }

        function _animateIn(grp, duration, delay) {
            const entries = _collectMats(grp).map(function (mt) {
                mt.transparent = true;
                const hasEm = !!mt.emissive;
                return { m: mt, o: mt.opacity, hasEm: hasEm };
            });
            entries.forEach(function (x) { x.m.opacity = 0; });
            const glow = new THREE.Color(0xe94560);
            _addAnim(duration || 320, (delay === undefined ? 120 : delay), function (e) {
                entries.forEach(function (x) {
                    x.m.opacity = x.o * e;
                    if (x.hasEm) x.m.emissive.copy(glow).multiplyScalar(0.35 * (1 - e));
                });
            }, function () {
                entries.forEach(function (x) {
                    x.m.opacity = x.o;
                    x.m.transparent = false;
                    if (x.hasEm) x.m.emissive.setRGB(0, 0, 0);
                    x.m.needsUpdate = true;
                });
            });
        }

        function _animateMove(grp, delta) {
            grp.position.copy(delta);
            _addAnim(360, 0, function (e) {
                grp.position.set(delta.x * (1 - e), delta.y * (1 - e), delta.z * (1 - e));
            }, function () {
                grp.position.set(0, 0, 0);
            });
        }

        function _congruent(a, b) {
            // Same shape (bounding box + vertex count) => treat as moved.
            const ba = new THREE.Box3().setFromObject(a);
            const bb = new THREE.Box3().setFromObject(b);
            const sa = ba.getSize(new THREE.Vector3());
            const sb = bb.getSize(new THREE.Vector3());
            if (Math.abs(sa.x - sb.x) > 0.5 || Math.abs(sa.y - sb.y) > 0.5 ||
                Math.abs(sa.z - sb.z) > 0.5) return null;
            let va = 0, vb = 0;
            a.traverse(function (o) { if (o.geometry && o.geometry.attributes.position) va += o.geometry.attributes.position.count; });
            b.traverse(function (o) { if (o.geometry && o.geometry.attributes.position) vb += o.geometry.attributes.position.count; });
            if (va !== vb) return null;
            const ca = ba.getCenter(new THREE.Vector3());
            const cb = bb.getCenter(new THREE.Vector3());
            const d = ca.sub(cb);
            return d.length() > 0.5 ? d : null;
        }

        function renderGeometry(meshes) {
            markViewDirty();
            _finishAnims();
            // Mirror sets this: skip the slide path so the old handing
            // ghosts out red in place and the new one fades in, instead
            // of elements gliding across.
            const noSlide = !!window._noSlideOnce;
            window._noSlideOnce = false;
            // Mirror gets a slower, more legible crossfade (2x).
            const outMs = noSlide ? 520 : undefined;
            const inMs = noSlide ? 640 : undefined;
            const inDelay = noSlide ? 240 : undefined;
            if (!staircaseGroup) {
                staircaseGroup = new THREE.Group();
                scene.add(staircaseGroup);
                markViewDirty();
            }
            const seen = new Set();
            meshes.forEach(function (m, idx) {
                const name = m.name || ('mesh-' + idx);
                seen.add(name);
                const fp = meshFingerprint(m);
                const old = _liveMeshes.get(name);
                if (old && old.userData.fp === fp) return;  // untouched
                const grp = buildMeshObject(m);
                if (!grp) {
                    if (old) { staircaseGroup.remove(old); _disposeGroup(old); _liveMeshes.delete(name); }
                    return;
                }
                grp.userData = { fp: fp };
                staircaseGroup.add(grp);
                _liveMeshes.set(name, grp);
                if (old) {
                    const delta = (_reducedMotion || noSlide) ? null : _congruent(old, grp);
                    staircaseGroup.remove(old);
                    if (delta) {
                        _disposeGroup(old);
                        _animateMove(grp, delta);
                        return;
                    }
                    if (_reducedMotion) { _disposeGroup(old); }
                    else { staircaseGroup.add(old); _animateOut(old, outMs); }
                }
                if (!_reducedMotion) _animateIn(grp, inMs, inDelay);
            });
            _liveMeshes.forEach(function (grp, name) {
                if (seen.has(name)) return;
                _liveMeshes.delete(name);
                if (_reducedMotion) {
                    staircaseGroup.remove(grp);
                    _disposeGroup(grp);
                } else {
                    _animateOut(grp, outMs);
                }
            });
        }

        // ─── AUTO-ROTATE ───
        function toggleSpin() {
            controls.autoRotate = !controls.autoRotate;
            controls.autoRotateSpeed = 1.2;
            const b = document.getElementById('spin-btn');
            b.classList.toggle('active', controls.autoRotate);
            b.setAttribute('aria-pressed', controls.autoRotate ? 'true' : 'false');
        }

        let dimensionGroup = null;

        let _lastDims = null;
        function _measureComp(v) { return _units === 'imperial' ? formatFtIn(v) : v.toFixed(0); }

        function renderDimensions(dims) {
            _lastDims = dims;
            // Remove old dimension objects
            if (dimensionGroup) {
                overlayScene.remove(dimensionGroup);
                dimensionGroup.traverse(child => {
                    if (child.geometry) child.geometry.dispose();
                    if (child.material) {
                        if (child.material.map) child.material.map.dispose();
                        child.material.dispose();
                    }
                });
            }
            dimensionGroup = new THREE.Group();

            if (!dims || dims.length === 0) { overlayScene.add(dimensionGroup); markViewDirty(); return; }

            const DIM_OFFSET = 350;  // mm offset from stair edge
            const TICK_LEN = 80;     // tick mark length
            const LINE_COLOR = 0x00ccff;

            dims.forEach(d => {
                // d.p1, d.p2 are in IFC plan coords (X, Y at Z=0)
                // Three.js: X=ifc_x, Y=ifc_z, Z=-ifc_y
                const FLOOR_Y = 10;
                const p1 = new THREE.Vector3(d.p1[0], FLOOR_Y, -d.p1[1]);
                const p2 = new THREE.Vector3(d.p2[0], FLOOR_Y, -d.p2[1]);

                // Use explicit normal from backend (IFC 2D coords),
                // converted to Three.js: (ifc_nx, 0, -ifc_ny)
                const ifc_nx = d.norm ? d.norm[0] : 1;
                const ifc_ny = d.norm ? d.norm[1] : 0;
                const norm = new THREE.Vector3(ifc_nx, 0, -ifc_ny);

                const o1 = p1.clone().add(norm.clone().multiplyScalar(DIM_OFFSET));
                const o2 = p2.clone().add(norm.clone().multiplyScalar(DIM_OFFSET));

                // Helper: create a thin cylinder between two points
                function addTube(a, b, radius) {
                    const mid = new THREE.Vector3().addVectors(a, b).multiplyScalar(0.5);
                    const length = a.distanceTo(b);
                    if (length < 0.1) return;
                    const geo = new THREE.CylinderGeometry(radius, radius, length, 6);
                    const mat = new THREE.MeshBasicMaterial({ color: LINE_COLOR, depthTest: false });
                    const mesh = new THREE.Mesh(geo, mat);
                    mesh.position.copy(mid);
                    const axis = new THREE.Vector3().subVectors(b, a).normalize();
                    const up = new THREE.Vector3(0, 1, 0);
                    const quat = new THREE.Quaternion().setFromUnitVectors(up, axis);
                    mesh.quaternion.copy(quat);
                    mesh.renderOrder = 999;
                    dimensionGroup.add(mesh);
                }

                // Dimension line (main line between offset endpoints)
                addTube(o1, o2, 3);

                // Extension lines (from measurement point to beyond dimension line)
                const extEnd1 = o1.clone().add(norm.clone().multiplyScalar(40));
                const extEnd2 = o2.clone().add(norm.clone().multiplyScalar(40));
                addTube(p1, extEnd1, 2);
                addTube(p2, extEnd2, 2);

                // Tick marks at each end
                const t1a = o1.clone().add(norm.clone().multiplyScalar(-TICK_LEN/2));
                const t1b = o1.clone().add(norm.clone().multiplyScalar(TICK_LEN/2));
                addTube(t1a, t1b, 3);
                const t2a = o2.clone().add(norm.clone().multiplyScalar(-TICK_LEN/2));
                const t2b = o2.clone().add(norm.clone().multiplyScalar(TICK_LEN/2));
                addTube(t2a, t2b, 3);

                // Label sprite at midpoint of dimension line
                const mid = new THREE.Vector3().addVectors(o1, o2).multiplyScalar(0.5);
                mid.add(norm.clone().multiplyScalar(80));
                const sprite = makeLabelSprite(unitLabel(d.label));
                sprite.position.copy(mid);
                sprite.userData.isDimLabel = true;
                sprite.scale.set(600, 75, 1);  // initial; overridden in animate()
                sprite.renderOrder = 1000;
                dimensionGroup.add(sprite);
            });

            overlayScene.add(dimensionGroup);
            markViewDirty();
        }

        function makeLabelSprite(text) {
            const canvas = document.createElement('canvas');
            canvas.width = 1024;
            canvas.height = 128;
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, 1024, 128);
            const lines = text.split('\n');
            const nLines = lines.length;
            // Auto-size font to fit the canvas
            let fontSize = nLines > 1 ? 40 : 56;
            ctx.font = 'bold ' + fontSize + 'px Arial';
            const maxLineW = Math.max(...lines.map(l => ctx.measureText(l).width));
            while (maxLineW > 980 && fontSize > 20) {
                fontSize -= 2;
                ctx.font = 'bold ' + fontSize + 'px Arial';
            }
            // Background: sized to text content + small padding
            const pad = 24;
            const measuredW = Math.max(...lines.map(l => ctx.measureText(l).width));
            const bgW = measuredW + pad * 2;
            const lineH = fontSize * 1.2;
            const totalTextH = nLines * lineH;
            const bgH = totalTextH + pad;
            const bgX = (1024 - bgW) / 2;
            const bgY = (128 - bgH) / 2;
            ctx.fillStyle = 'rgba(10, 10, 26, 0.7)';
            ctx.fillRect(bgX, bgY, bgW, bgH);
            // Draw text lines
            ctx.fillStyle = '#00ccff';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            const startY = 64 - (nLines - 1) * lineH / 2;
            for (let i = 0; i < nLines; i++) {
                ctx.fillText(lines[i], 512, startY + i * lineH);
            }
            const tex = new THREE.CanvasTexture(canvas);
            const mat = new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true });
            return new THREE.Sprite(mat);
        }

        function createWinderPolygonMesh(m) {
            // Render a winder tread from an explicit 2D profile polygon.
            // Profile points are in IFC coordinates (X, Y). Z is the base height.
            const pts = m.profile;
            if (!pts || pts.length < 3) return null;

            const shape = new THREE.Shape();
            shape.moveTo(pts[0][0], pts[0][1]);
            for (let i = 1; i < pts.length; i++) {
                shape.lineTo(pts[i][0], pts[i][1]);
            }
            shape.lineTo(pts[0][0], pts[0][1]);

            const extrudeSettings = {
                depth: m.thickness,
                bevelEnabled: false,
            };

            const geo = new THREE.ExtrudeGeometry(shape, extrudeSettings);
            const mat = new THREE.MeshPhongMaterial({
                color: new THREE.Color(m.color),
                flatShading: true,
            });
            const mesh = new THREE.Mesh(geo, mat);

            // ExtrudeGeometry extrudes along +Z. Rotate -90° around X to make horizontal (Y-up in Three.js).
            mesh.rotation.x = -Math.PI / 2;
            // Position: IFC Z maps to Three.js Y
            mesh.position.set(0, m.z, 0);

            // Add wireframe edges
            const edges = new THREE.EdgesGeometry(geo);
            const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x333355 }));
            line.rotation.x = -Math.PI / 2;
            line.position.set(0, m.z, 0);

            const group = new THREE.Group();
            group.add(mesh);
            group.add(line);
            return group;
        }

        function createStringerMesh(m) {
            // Stringer: side profile in IFC Y-Z plane, extruded by thickness in X.
            // m.profile = [[y,z], ...] in IFC coords
            // m.x = IFC X position of the stringer centre
            // m.thickness = extrusion depth (25mm)
            // m.axis = 'y' (extrude along IFC Y) or 'x' (extrude along IFC X, default)
            const pts = m.profile;
            if (!pts || pts.length < 3) return null;

            const shape = new THREE.Shape();
            shape.moveTo(pts[0][0], pts[0][1]);
            for (let i = 1; i < pts.length; i++) {
                shape.lineTo(pts[i][0], pts[i][1]);
            }
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, {
                depth: m.thickness,
                bevelEnabled: false,
            });
            const mat = new THREE.MeshPhongMaterial({
                color: new THREE.Color(m.color),
                flatShading: true,
            });
            const mesh = new THREE.Mesh(geo, mat);

            if (m.axis === 'y') {
                // Profile in IFC X-Z plane, extrude along IFC +Y (Three.js -Z).
                // No rotation: local X→X, local Y→Y (IFC Z→Three Y), extrude→+Z.
                // Position so extrusion spans from Three.js Z = -m.y to -(m.y+thickness).
                mesh.position.set(0, 0, -(m.y + m.thickness));
            } else {
                // Profile in IFC Y-Z plane, extrude along IFC +X (Three.js +X).
                // Rotate Y 90°: local X (IFC Y)→-Z, local Y (IFC Z)→+Y, extrude→+X.
                mesh.rotation.y = Math.PI / 2;
                mesh.position.set(m.x, 0, 0);
            }

            const edges = new THREE.EdgesGeometry(geo);
            const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x333355 }));
            line.rotation.copy(mesh.rotation);
            line.position.copy(mesh.position);

            const group = new THREE.Group();
            group.add(mesh);
            group.add(line);
            return group;
        }

        function createWinderMesh(m) {
            const width = m.width;
            const thickness = m.thickness;
            const aStart = m.angleStart;
            const aEnd = m.angleEnd;
            const color = m.color;
            const hp = m.halfPost || 0;
            const quarter = Math.PI / 4;
            const eps = 1e-9;

            const shape = new THREE.Shape();

            // Shape coords (local_x, local_y) map to IFC (X, Y) offsets from pivot.
            // If halfPost > 0, inner tip wraps around the newel post.

            if (m.type === 'winder') {
                const turnDir = m.turnDirection || 'left';
                const xSign = turnDir === 'left' ? 1 : -1;
                const straddles = aStart < quarter - eps && aEnd > quarter + eps;

                function outer1(angle) {
                    if (angle < eps) return [xSign * width, 0];
                    if (angle > Math.PI / 2 - eps) return [0, width];
                    if (angle < quarter)
                        return [xSign * width, width * Math.tan(angle)];
                    return [xSign * width / Math.tan(angle), width];
                }

                if (hp <= 0) {
                    const s = outer1(aStart), e = outer1(aEnd);
                    shape.moveTo(0, 0);
                    shape.lineTo(s[0], s[1]);
                    if (straddles) shape.lineTo(xSign * width, width);
                    shape.lineTo(e[0], e[1]);
                    shape.lineTo(0, 0);
                } else {
                    function inner1(angle) {
                        if (angle < eps) return [xSign * hp, 0];
                        if (angle > Math.PI / 2 - eps) return [0, hp];
                        if (angle < quarter)
                            return [xSign * hp, hp * Math.tan(angle)];
                        return [xSign * hp / Math.tan(angle), hp];
                    }
                    const iS = inner1(aStart), oS = outer1(aStart);
                    const oE = outer1(aEnd), iE = inner1(aEnd);
                    shape.moveTo(iS[0], iS[1]);
                    shape.lineTo(oS[0], oS[1]);
                    if (straddles) shape.lineTo(xSign * width, width);
                    shape.lineTo(oE[0], oE[1]);
                    shape.lineTo(iE[0], iE[1]);
                    if (straddles) shape.lineTo(xSign * hp, hp);
                    shape.lineTo(iS[0], iS[1]);
                }
            } else {
                // Turn 2 winder
                const t1d = m.turn1Direction || 'left';
                const t2d = m.turn2Direction || 'left';
                const xSign = ((t1d === 'left' && t2d === 'left') ||
                               (t1d === 'right' && t2d === 'left')) ? -1 : 1;
                const straddles = aStart < quarter - eps && aEnd > quarter + eps;

                function outer2(angle) {
                    if (angle < eps) return [0, width];
                    if (angle > Math.PI / 2 - eps) return [xSign * width, 0];
                    if (angle < quarter)
                        return [xSign * width * Math.tan(angle), width];
                    return [xSign * width, width / Math.tan(angle)];
                }

                if (hp <= 0) {
                    const s = outer2(aStart), e = outer2(aEnd);
                    shape.moveTo(0, 0);
                    shape.lineTo(s[0], s[1]);
                    if (straddles) shape.lineTo(xSign * width, width);
                    shape.lineTo(e[0], e[1]);
                    shape.lineTo(0, 0);
                } else {
                    function inner2(angle) {
                        if (angle < eps) return [0, hp];
                        if (angle > Math.PI / 2 - eps) return [xSign * hp, 0];
                        if (angle < quarter)
                            return [xSign * hp * Math.tan(angle), hp];
                        return [xSign * hp, hp / Math.tan(angle)];
                    }
                    const iS = inner2(aStart), oS = outer2(aStart);
                    const oE = outer2(aEnd), iE = inner2(aEnd);
                    shape.moveTo(iS[0], iS[1]);
                    shape.lineTo(oS[0], oS[1]);
                    if (straddles) shape.lineTo(xSign * width, width);
                    shape.lineTo(oE[0], oE[1]);
                    shape.lineTo(iE[0], iE[1]);
                    if (straddles) shape.lineTo(xSign * hp, hp);
                    shape.lineTo(iS[0], iS[1]);
                }
            }

            const extrudeSettings = {
                depth: thickness,
                bevelEnabled: false,
            };

            const geo = new THREE.ExtrudeGeometry(shape, extrudeSettings);
            const mat = new THREE.MeshPhongMaterial({
                color: new THREE.Color(color),
                flatShading: true,
            });
            const mesh = new THREE.Mesh(geo, mat);

            // ExtrudeGeometry extrudes along +Z. Rotate -90° around X to make horizontal.
            mesh.rotation.x = -Math.PI / 2;
            mesh.position.set(m.position[0], m.position[1], m.position[2]);

            return mesh;
        }

        // ─── MEASURE TOOL ───
        let measureActive = false;
        let measurePoints = [];      // array of THREE.Vector3 (0, 1, or 2 points)
        let measureGroup = null;     // THREE.Group for markers + line
        let snapMarker = null;       // visual snap indicator
        const SNAP_RADIUS = 30;      // pixel radius for vertex snapping

        function toggleMeasure() {
            measureActive = !measureActive;
            const overlay = document.getElementById('measure-overlay');
            const viewport = document.getElementById('viewport');

            overlay.classList.toggle('visible', measureActive);
            viewport.classList.toggle('measuring', measureActive);

            if (measureActive) {
                clearMeasurement();
                document.getElementById('measure-hint').textContent = 'Click a corner or edge — snaps to vertices';
                document.getElementById('measure-result').textContent = '--';
                document.getElementById('measure-components').textContent = '';
                document.getElementById('viewport').addEventListener('mousemove', onMeasureHover);
            } else {
                clearMeasurement();
                removeSnapMarker();
                document.getElementById('viewport').removeEventListener('mousemove', onMeasureHover);
            }
        }

        function clearMeasurement() {
            measurePoints = [];
            if (measureGroup) {
                overlayScene.remove(measureGroup);
                measureGroup.traverse(child => {
                    if (child.geometry) child.geometry.dispose();
                    if (child.material) child.material.dispose();
                });
                measureGroup = null;
            }
        }

        function removeSnapMarker() {
            if (snapMarker) {
                overlayScene.remove(snapMarker);
                if (snapMarker.geometry) snapMarker.geometry.dispose();
                if (snapMarker.material) snapMarker.material.dispose();
                snapMarker = null;
            }
        }

        function showSnapMarker(point) {
            removeSnapMarker();
            const geo = new THREE.SphereGeometry(6, 16, 16);
            const mat = new THREE.MeshBasicMaterial({ color: 0x00ffcc, transparent: true, opacity: 0.9 });
            snapMarker = new THREE.Mesh(geo, mat);
            snapMarker.position.copy(point);
            overlayScene.add(snapMarker);
        }

        function getWorldVertices(mesh) {
            // Extract unique world-space vertices from a mesh's geometry
            const geo = mesh.geometry;
            const verts = [];
            const seen = new Set();
            if (geo.index) {
                const pos = geo.attributes.position;
                for (let i = 0; i < geo.index.count; i++) {
                    const idx = geo.index.getX(i);
                    const key = idx;
                    if (seen.has(key)) continue;
                    seen.add(key);
                    const v = new THREE.Vector3().fromBufferAttribute(pos, idx);
                    mesh.localToWorld(v);
                    verts.push(v);
                }
            } else if (geo.attributes.position) {
                const pos = geo.attributes.position;
                for (let i = 0; i < pos.count; i++) {
                    const v = new THREE.Vector3().fromBufferAttribute(pos, i);
                    mesh.localToWorld(v);
                    // Deduplicate by rounding to 0.1mm
                    const k = Math.round(v.x*10) + ',' + Math.round(v.y*10) + ',' + Math.round(v.z*10);
                    if (!seen.has(k)) {
                        seen.add(k);
                        verts.push(v);
                    }
                }
            }
            return verts;
        }

        function findSnapPoint(mouse, raycaster) {
            // Cast ray to find hit surface, then snap to nearest vertex
            const intersects = raycaster.intersectObjects(staircaseGroup.children, true);
            if (intersects.length === 0) return null;

            const hit = intersects[0];
            const hitPoint = hit.point.clone();

            // Collect vertices from the hit mesh and nearby meshes
            let candidates = [];

            // Get vertices from the hit object
            if (hit.object && hit.object.geometry) {
                candidates = candidates.concat(getWorldVertices(hit.object));
            }

            // Also check sibling meshes near the hit point for edge/corner snapping
            if (hit.object.parent) {
                hit.object.parent.traverse(child => {
                    if (child === hit.object) return;
                    if (!child.geometry || !child.geometry.attributes) return;
                    // Only consider nearby geometry (within stair width distance)
                    if (child.position.distanceTo(hit.object.position) < 2000) {
                        candidates = candidates.concat(getWorldVertices(child));
                    }
                });
            }

            // Find closest vertex to the hit point in screen space
            let bestDist = Infinity;
            let bestVert = null;

            // Project hit point to screen
            const hitScreen = hitPoint.clone().project(camera);

            for (const v of candidates) {
                const vScreen = v.clone().project(camera);
                const dx = (vScreen.x - hitScreen.x) * renderer.domElement.width / 2;
                const dy = (vScreen.y - hitScreen.y) * renderer.domElement.height / 2;
                const screenDist = Math.sqrt(dx * dx + dy * dy);

                if (screenDist < SNAP_RADIUS && screenDist < bestDist) {
                    bestDist = screenDist;
                    bestVert = v;
                }
            }

            return bestVert || hitPoint;
        }

        function onMeasureHover(event) {
            if (!measureActive || !staircaseGroup) return;

            const container = document.getElementById('viewport');
            const rect = container.getBoundingClientRect();
            const mouse = new THREE.Vector2(
                ((event.clientX - rect.left) / rect.width) * 2 - 1,
                -((event.clientY - rect.top) / rect.height) * 2 + 1
            );

            const raycaster = new THREE.Raycaster();
            raycaster.setFromCamera(mouse, camera);

            const snap = findSnapPoint(mouse, raycaster);
            if (snap) {
                showSnapMarker(snap);
            } else {
                removeSnapMarker();
            }
        }

        function addMeasureMarker(point, color) {
            if (!measureGroup) {
                measureGroup = new THREE.Group();
                overlayScene.add(measureGroup);
            }
            const geo = new THREE.SphereGeometry(8, 12, 12);
            const mat = new THREE.MeshBasicMaterial({ color: color });
            const sphere = new THREE.Mesh(geo, mat);
            sphere.position.copy(point);
            measureGroup.add(sphere);
        }

        function drawMeasureLine(a, b) {
            if (!measureGroup) return;
            const geo = new THREE.BufferGeometry().setFromPoints([a, b]);
            const mat = new THREE.LineBasicMaterial({ color: 0xff4466, linewidth: 2 });
            const line = new THREE.Line(geo, mat);
            measureGroup.add(line);

            // Dashed axis-aligned extension lines for clarity
            const dashMat = new THREE.LineDashedMaterial({
                color: 0xff446666, dashSize: 10, gapSize: 6
            });

            // Horizontal component line (along XZ at a.y)
            if (Math.abs(a.x - b.x) > 1 || Math.abs(a.z - b.z) > 1) {
                const hPts = [a, new THREE.Vector3(b.x, a.y, b.z)];
                const hGeo = new THREE.BufferGeometry().setFromPoints(hPts);
                const hLine = new THREE.Line(hGeo, dashMat);
                hLine.computeLineDistances();
                measureGroup.add(hLine);

                // Vertical drop from b to the horizontal projection
                const vPts = [new THREE.Vector3(b.x, a.y, b.z), b];
                const vGeo = new THREE.BufferGeometry().setFromPoints(vPts);
                const vLine = new THREE.Line(vGeo, dashMat);
                vLine.computeLineDistances();
                measureGroup.add(vLine);
            }
        }

        function onMeasureClick(event) {
            if (!measureActive || !staircaseGroup) return;

            const container = document.getElementById('viewport');
            const rect = container.getBoundingClientRect();
            const mouse = new THREE.Vector2(
                ((event.clientX - rect.left) / rect.width) * 2 - 1,
                -((event.clientY - rect.top) / rect.height) * 2 + 1
            );

            const raycaster = new THREE.Raycaster();
            raycaster.setFromCamera(mouse, camera);

            const hitPoint = findSnapPoint(mouse, raycaster);
            if (!hitPoint) return;
            removeSnapMarker();

            if (measurePoints.length < 2) {
                measurePoints.push(hitPoint);
                addMeasureMarker(hitPoint, measurePoints.length === 1 ? 0x44ff66 : 0xff4466);

                if (measurePoints.length === 1) {
                    document.getElementById('measure-hint').textContent = 'Click a second point';
                    document.getElementById('measure-result').textContent = 'A set';
                } else {
                    // Two points — compute distance
                    const a = measurePoints[0];
                    const b = measurePoints[1];
                    drawMeasureLine(a, b);

                    const dist = a.distanceTo(b);
                    const dx = Math.abs(a.x - b.x);
                    const dy = Math.abs(a.y - b.y); // Three.js Y = height
                    const dz = Math.abs(a.z - b.z);
                    // Horizontal distance in Three.js XZ plane
                    const horiz = Math.sqrt(dx * dx + dz * dz);

                    document.getElementById('measure-result').textContent = fmtLen(dist);
                    document.getElementById('measure-components').innerHTML =
                        '\u0394X: ' + _esc(_measureComp(dx)) + '  \u0394Y: ' + _esc(_measureComp(dz)) + '  \u0394Z: ' + _esc(_measureComp(dy));
                    document.getElementById('measure-hint').textContent = 'Click to start new measurement';
                }
            } else {
                // Reset and start new measurement
                clearMeasurement();
                measurePoints.push(hitPoint);
                addMeasureMarker(hitPoint, 0x44ff66);
                document.getElementById('measure-hint').textContent = 'Click a second point';
                document.getElementById('measure-result').textContent = 'A set';
                document.getElementById('measure-components').textContent = '';
            }
        }

        // Attach measure click handler to the viewport
        document.getElementById('viewport').addEventListener('click', onMeasureClick);
        document.addEventListener('keydown', (e) => {
            if (_wizardOpen) return;
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
            if (e.key === 'm' || e.key === 'M') toggleMeasure();
            if (e.key === 'Escape' && measureActive) toggleMeasure();
        });

        // ─── DOWNLOAD FILENAME HELPER ───
        const _dlCounts = {};
        function getDownloadFilename(ext) {
            const now = new Date();
            const dd = String(now.getDate()).padStart(2, '0');
            const mm = String(now.getMonth() + 1).padStart(2, '0');
            const yy = String(now.getFullYear()).slice(-2);
            const dateStr = dd + '-' + mm + '-' + yy;
            const key = ext + '_' + dateStr;
            _dlCounts[key] = (_dlCounts[key] || 0) + 1;
            return 'StairSmith_' + dateStr + '_' + _dlCounts[key] + '.' + ext;
        }

        // ─── IFC DOWNLOAD ───
        let ifcReady = false;
        async function ensureIfcOpenShell() {
            if (ifcReady) return;
            const btn = document.querySelector('.btn-primary');
            btn.textContent = 'Installing IfcOpenShell...';
            await pyodide.loadPackage(["numpy", "shapely"]);
            await pyodide.runPythonAsync(`
import micropip
await micropip.install(["lark", "isodate", "python-dateutil", "typing_extensions"])
await micropip.install(
    "https://ifcopenshell.github.io/wasm-wheels/ifcopenshell-0.8.2+d50e806-cp312-cp312-emscripten_3_1_58_wasm32.whl")
`);
            const resp = await fetch('ifc_generator.py?v=' + Date.now());
            const src = await resp.text();
            pyodide.FS.writeFile('/home/pyodide/ifc_generator.py', src);
            await pyodide.runPythonAsync(`
import importlib, sys
if 'ifc_generator' in sys.modules:
    importlib.reload(sys.modules['ifc_generator'])
else:
    import ifc_generator
`);
            ifcReady = true;
        }

        async function downloadIFC() {
            if (!window.pyodideReady) { alert('Pyodide is still loading.'); return; }
            const params = getParams();
            const btn = document.querySelector('.btn-primary');
            btn.textContent = 'Generating...';
            btn.disabled = true;
            btn.classList.add('btn-hatched');
            try {
                await new Promise(function (r) {
                    requestAnimationFrame(function () { requestAnimationFrame(r); });
                });
                await ensureIfcOpenShell();
                btn.textContent = 'Generating IFC...';
                const paramsJSON = JSON.stringify(params);
                pyodide.globals.set('_params_json', paramsJSON);
                const ifcProxy = await pyodide.runPythonAsync(`
import json as _json
from ifc_generator import meshes_to_ifc as _to_ifc
_p = _json.loads(_params_json)
_meshes = generate_preview_geometry(_p)
_path = _to_ifc(_meshes)
with open(_path, 'rb') as _f:
    _data = _f.read()
import os; os.unlink(_path)
_data
`);
                const ifcBytes = ifcProxy.toJs();
                if (ifcProxy.destroy) ifcProxy.destroy();
                const blob = new Blob([ifcBytes], { type: 'application/x-step' });
                showDownloadReminder(blob, 'ifc');
            } catch (err) {
                alert('Error generating IFC: ' + err.message);
            } finally {
                btn.textContent = 'Download IFC File';
                btn.disabled = false;
                btn.classList.remove('btn-hatched');
            }
        }

        async function downloadDXF() {
            if (!window.pyodideReady) { alert('Pyodide is still loading. Please wait.'); return; }
            const params = getParams();
            const btn = document.getElementById('dxf-btn');
            btn.textContent = 'Generating...';
            btn.disabled = true;
            btn.classList.add('btn-hatched');
            try {
                // Let the hatch render and reach the compositor first.
                await new Promise(function (r) {
                    requestAnimationFrame(function () { requestAnimationFrame(r); });
                });
                const paramsJSON = JSON.stringify(params);
                pyodide.globals.set('_params_json', paramsJSON);
                pyodide.globals.set('_dxf_units', _units);
                const dxfString = await pyodide.runPythonAsync(`
import json as _json
from dxf_generator import meshes_to_dxf_string as _to_dxf
_p = _json.loads(_params_json)
_meshes = generate_preview_geometry(_p)
_to_dxf(_meshes, _p, _dxf_units)
`);
                const blob = new Blob([dxfString], { type: 'application/dxf' });
                showDownloadReminder(blob, 'dxf');
            } catch (err) {
                console.error('DXF generation error:', err);
                alert('Error generating DXF: ' + err.message);
            } finally {
                btn.textContent = 'Download DXF Plan';
                btn.disabled = false;
                btn.classList.remove('btn-hatched');
            }
        }

        // ─── PYODIDE INIT ───
        window.pyodideReady = false;
        async function initPyodide() {
            const status = document.getElementById('startup-loading-text');
            try {
                status.textContent = 'Loading Pyodide runtime...';
                window.pyodide = await loadPyodide();
                status.textContent = 'Loading micropip...';
                await pyodide.loadPackage('micropip');
                status.textContent = 'Loading stair engine...';
                const stairModules = [
                    'stair_constants.py',
                    'stair_balustrade.py',
                    'stair_winder_geometry.py',
                    'stair_flights.py',
                    'stair_preview.py',
                    'dxf_generator.py',
                    'stair_wizard.py',
                    'stair_plan.py',
                    'stair_diagrams.py',
                ];
                const v = Date.now();
                for (const mod of stairModules) {
                    const r = await fetch(mod + '?v=' + v);
                    const s = await r.text();
                    pyodide.FS.writeFile('/home/pyodide/' + mod, s);
                }
                status.textContent = 'Loading shapely...';
                await pyodide.loadPackage('shapely');
                await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, '/home/pyodide')
from stair_preview import generate_preview_geometry
`);
                window.pyodideReady = true;
                onPyodideReady();
            } catch (e) {
                status.textContent = 'Error: ' + e.message;
                console.error('Pyodide init failed:', e);
            }
        }

        // ─── INIT ───
        _captureSidebarDefaults();
        if (_units !== 'mm') setUnits(_units);
        initThree();
        onTypeChange();
        updateToggleState();
        updateDerived();
        initPyodide();
    


/* ---- CSP refactor: inline on*= handlers are now bound here (no 'unsafe-inline') ---- */
(function () {
  var ACTIONS = {
    'updatePreview': {ev:'change', fn:function(e){ updatePreview(); }},
    'updateDerived': {ev:'input', fn:function(e){ updateDerived(); }},
    'updateDerived_preview': {ev:'change', fn:function(e){ updateDerived(); updatePreview(); }},
    'selectWinderTurn_turn2': {ev:'click', fn:function(e){ selectWinderTurn('turn2-toggle'); }},
    'selectWinderTurn_turn1': {ev:'click', fn:function(e){ selectWinderTurn('turn1-toggle'); }},
    'selectTurn_right': {ev:'click', fn:function(e){ selectTurn('right-side-toggle'); }},
    'selectTurn_left': {ev:'click', fn:function(e){ selectTurn('left-side-toggle'); }},
    'winderInputChanged': {ev:'change', fn:function(e){ winderInputChanged(); }},
    'wizardNext': {ev:'click', fn:function(e){ wizardNext(); }},
    'wizardBack': {ev:'click', fn:function(e){ wizardBack(); }},
    'transferStep_3_2': {ev:'click', fn:function(e){ transferStep(3,2); }},
    'transferStep_2_3': {ev:'click', fn:function(e){ transferStep(2,3); }},
    'transferStep_2_1': {ev:'click', fn:function(e){ transferStep(2,1); }},
    'transferStep_1_2': {ev:'click', fn:function(e){ transferStep(1,2); }},
    'toggleSpin': {ev:'click', fn:function(e){ toggleSpin(); }},
    'togglePanelCollapse': {ev:'click', fn:function(e){ togglePanelCollapse(); }},
    'toggleMeasureMobile': {ev:'click', fn:function(e){ toggleMeasureMobile(); }},
    'toggleDrawer': {ev:'click', fn:function(e){ toggleDrawer(); }},
    'toggleAO': {ev:'click', fn:function(e){ toggleAO(); }},
    'mirrorToggle': {ev:'click', fn:function(e){ this.classList.toggle('active'); mirrorSides(); window._noSlideOnce = true; updatePreview(); }},
    'toggleMoreTypes': {ev:'click', fn:function(e){ var row = document.getElementById('more-types-row'); var show = (row.style.display === 'none' || row.style.display === ''); row.style.display = show ? 'block' : 'none'; this.classList.toggle('active', show); this.innerHTML = show ? 'More stair types &#9652;' : 'More stair types &#9662;'; }},
    'selectYType': {ev:'click', fn:function(e){ var sel = document.getElementById('staircase_type'); sel.value = this.dataset.type; onTypeChange(); updatePreview(); }},
    'shareToX': {ev:'click', fn:function(e){ shareToX(); }},
    'shareToLinkedIn': {ev:'click', fn:function(e){ shareToLinkedIn(); }},
    'shareToFacebook': {ev:'click', fn:function(e){ shareToFacebook(); }},
    'openWizard': {ev:'click', fn:function(e){ openWizard(); }},
    'openShareModal': {ev:'click', fn:function(e){ openShareModal(); }},
    'downloadShareImage': {ev:'click', fn:function(e){ downloadShareImage(); }},
    'downloadIFC': {ev:'click', fn:function(e){ downloadIFC(); }},
    'downloadDXF': {ev:'click', fn:function(e){ downloadDXF(); }},
    'confirmDownload': {ev:'click', fn:function(e){ confirmDownload(); }},
    'closeWizard_true': {ev:'click', fn:function(e){ closeWizard(true); }},
    'closeShareModal': {ev:'click', fn:function(e){ closeShareModal(); }},
    'closeDrawer': {ev:'click', fn:function(e){ closeDrawer(); }},
    'updateHalfLandingDerived_preview': {ev:'change', fn:function(e){ updateHalfLandingDerived(); updatePreview(); }},
    'onTypeChange_preview': {ev:'change', fn:function(e){ onTypeChange(); updatePreview(); }},
    'onLandingOversizeChange': {ev:'change', fn:function(e){ onLandingOversizeChange(); }}
  };
  function bindActions() {
    var els = document.querySelectorAll('[data-act]');
    for (var i = 0; i < els.length; i++) {
      (function (el) {
        var key = el.getAttribute('data-act');
        var a = Object.prototype.hasOwnProperty.call(ACTIONS, key) ? ACTIONS[key] : null;
        if (!a) return;
        el.addEventListener(a.ev, function (e) { a.fn.call(el, e); });
      })(els[i]);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bindActions);
  else bindActions();
})();
