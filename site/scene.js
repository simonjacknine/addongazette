const GazetteScene = (() => {
    const $ = (s) => document.getElementById(s),
        qs = (s) => document.querySelector(s),
        pi = Math.PI,
        ta = 2 * pi;
    let seed = 4,
        rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
    const blend = (v, min = 0, max = 1) => Math.min(max, Math.max(min, v));
    // Seeded mountain ridges and trees stay in place across theme changes.
    function landscape() {
        const cn = $("vista"),
            w = innerWidth,
            h = innerHeight,
            ds = Math.min(2, window.devicePixelRatio, 2500 / w),
            light = document.documentElement.dataset.theme === "light";
        cn.width = w * ds;
        cn.height = h * ds;
        const c = cn.getContext("2d");
        c.scale(ds, ds);
        seed = 5781;
        let grd = c.createLinearGradient(0, 0, 0, h);
        const stops = light
            ? ["#f7f0dc", "#f3e7c9", "#efe2c2", "#c6ceba", "#ece4ca"]
            : ["#061013", "#09191d", "#0d2b31", "#245358", "#071318"];
        [0, 0.38, 0.6, 0.81, 1].forEach((s, i) => grd.addColorStop(s, stops[i]));
        c.fillStyle = grd;
        c.fillRect(0, 0, w, h);
        const col = light ? "#945a23" : "#f9d496";
        for (let i = 0; i < 420; i++) {
            let x = w * rand(),
                y = h * (0.04 + rand() * 0.65),
                r = rand() ** 3 * 1.1 + 0.2;
            c.globalAlpha = rand() * 0.65;
            c.fillStyle = col;
            c.beginPath();
            c.arc(x, y, r, 0, ta);
            c.fill();
            if (i % 30 === 0) {
                c.fillRect(x - 4, y - 0.35, 8, 0.7);
                c.fillRect(x - 0.35, y - 4, 0.7, 8);
            }
        }
        c.globalAlpha = 1;
        function tree(x, y, l) {
            c.fillRect(x - 0.5, y - l, 1, l * 1.2);
            c.beginPath();
            c.moveTo(x, y - l);
            for (const dir of [1, -1]) {
                for (let i = 0; i < 14; i++) {
                    const dy = i / 15,
                        dx = (0.14 + rand() * 0.09) * l * dy * dir;
                    c.lineTo(x + dx, y - l + dy * l);
                    c.lineTo(x + dx * 0.42, y - l + dy * l * 0.88);
                }
                c.lineTo(x, y);
                c.lineTo(x, y - l);
            }
            c.fill();
        }
        for (let j = 0; j < 6; j++) {
            let points = [];
            function split(x, y, u, v, a) {
                if (u - x < 1.6) {
                    points.push([x, y]);
                    return;
                }
                const m = (x + u) / 2,
                    z = (v + y) / 2 + (rand() - 0.49) * a;
                split(x, y, m, z, a * 0.62);
                split(m, z, u, v, a * 0.62);
            }
            const ridge = [
                [0.53, 0.61, 0.64, 0.59, 0.56, 0.63, 0.54, 0.42, 0.49, 0.33, 0.41],
                [0.58, 0.68, 0.67, 0.67, 0.64, 0.61, 0.47, 0.56, 0.54, 0.44, 0.47],
                [0.63, 0.69, 0.79, 0.72, 0.69, 0.67, 0.63, 0.59, 0.62, 0.48, 0.42],
                [0.67, 0.76, 0.8, 0.79, 0.78, 0.72, 0.7, 0.73, 0.68, 0.6, 0.51],
                [0.81, 0.85, 0.85, 0.89, 0.86, 0.81, 0.82, 0.77, 0.77, 0.71, 0.64],
                [0.9, 0.94, 0.99, 0.97, 0.92, 0.89, 0.88, 0.86, 0.85, 0.84, 0.78]
            ][j];
            for (let i = 0; i < 10; i++)
                split((i * w) / 10, h * ridge[i], ((i + 1) * w) / 10, h * ridge[i + 1], (j < 3 ? 0.1 : 0.052) * h);
            c.fillStyle = (
                light
                    ? ["#c4c6a9", "#9db6aa", "#859e97", "#577a79", "#47625a", "#233e42"]
                    : ["#275459", "#204950", "#163a41", "#0e3036", "#09252b", "#06171c"]
            )[j];
            c.globalAlpha = light ? 0.21 + j * 0.016 : 0.72;
            c.beginPath();
            c.moveTo(0, h);
            for (const [x, y] of points) c.lineTo(x, y);
            c.lineTo(w + 1, points.at(-1)[1]);
            c.lineTo(w + 1, h);
            c.fill();
            c.strokeStyle = light ? "#4a634f" : "#a2bfad";
            c.lineWidth = 0.75;
            c.globalAlpha = light ? 0.24 : 0.18;
            c.stroke();
            if (j < 3) {
                c.globalAlpha = light ? 0.15 : 0.13;
                c.beginPath();
                for (let i = 1; i < points.length; i++) {
                    let [x, y] = points[i],
                        len = rand() * h * 0.12;
                    if (points[i - 1][1] < y) len *= 0.22;
                    c.moveTo(x, y);
                    for (let k = 1; k <= 7; k++) c.lineTo(x - len * 0.072 * k + rand() * 2.6, y + (k * len) / 7);
                }
                c.stroke();
            } else {
                c.globalAlpha = light ? 0.24 : 0.95;
                for (const [x, y] of points) {
                    if (rand() < 0.43)
                        tree(
                            x,
                            y + 3,
                            (4 + rand() ** 2 * h * (0.055 + (j - 3) * 0.035)) * (0.36 + Math.abs(x / w - 0.36))
                        );
                }
            }
        }
        c.globalAlpha = 1;
        grd = c.createLinearGradient(0, 0, w, 0);
        [0, 0.13, 0.35, 0.6, 0.82, 1].forEach((z, i) =>
            grd.addColorStop(
                z,
                (light ? "rgba(246,239,218," : "rgba(5,15,18,") + [0.6, 0.81, 0.81, 0.34, 0.06, 0.24][i] + ")"
            )
        );
        c.fillStyle = grd;
        c.fillRect(0, 0, w, h);
        grd = c.createLinearGradient(0, 0, 0, h);
        grd.addColorStop(0, light ? "#fcf3dc33" : "#06131533");
        grd.addColorStop(0.72, "transparent");
        grd.addColorStop(0.96, light ? "#eee8d7e8" : "#061217f5");
        c.fillStyle = grd;
        c.fillRect(0, 0, w, h);
        const ring = $("compass").getContext("2d");
        ring.setTransform(2, 0, 0, 2, 620, 620);
        ring.clearRect(-310, -310, 620, 620);
        ring.strokeStyle = ring.fillStyle = light ? "#976432" : "#e9b86b";
        function arc(r, a, alpha, dashes = []) {
            ring.globalAlpha = alpha;
            ring.lineWidth = a;
            ring.setLineDash(dashes);
            ring.beginPath();
            ring.arc(0, 0, r, 0, ta);
            ring.stroke();
            ring.setLineDash([]);
        }
        arc(287, 0.7, 0.42);
        arc(281, 0.55, 0.72);
        arc(265, 1, 0.5);
        arc(259, 1, 0.25, [2, 6]);
        arc(235, 1, 0.26);
        for (let n = 0; n < 240; n++) {
            ring.save();
            ring.rotate((n * ta) / 240);
            ring.lineWidth = n % 10 ? 0.7 : 1.45;
            ring.globalAlpha = n % 10 ? 0.44 : 0.75;
            ring.beginPath();
            ring.moveTo(0, -281);
            ring.lineTo(0, -281 + (n % 10 ? (n % 5 ? 5 : 9) : 15));
            ring.stroke();
            if (n % 30 === 0) {
                ring.beginPath();
                ring.moveTo(0, -306);
                ring.lineTo(8, -280);
                ring.lineTo(0, -245);
                ring.lineTo(-8, -280);
                ring.closePath();
                ring.stroke();
                ring.beginPath();
                ring.moveTo(0, -302);
                ring.lineTo(6, -280);
                ring.lineTo(0, -256);
                ring.fill();
            } else if (n % 15 === 0) {
                ring.beginPath();
                ring.arc(0, -287, 3.8, 0, ta);
                ring.fill();
            }
            ring.restore();
        }
    }
    // Each stroke replaces only the active strip of the 512px masthead.
    const poses = GAZETTE_POSES;
    let frame, timer;
    const mq = matchMedia("(prefers-reduced-motion: reduce)");
    const moving = () => !document.documentElement.classList.contains("reduce") && !mq.matches;
    const pen = $("quill"),
        front = $("front"),
        ctx = front.getContext("2d"),
        cover = $("paperSource"),
        ink = $("inkSource");
    function finish() {
        cancelAnimationFrame(frame);
        ctx.drawImage(cover, 0, 0);
        pen.removeAttribute("style");
        qs(".scene").classList.remove("writing");
    }
    function animate() {
        if (!cover.naturalWidth || !ink.naturalWidth) return;
        finish();
        if (!moving() || document.body.dataset.chapter !== "start") return;
        qs(".scene").classList.add("writing");
        let start = performance.now();
        function draw(now) {
            let t = (now - start) / 1000,
                progress = blend((t - 0.35) / 1.52),
                s = progress * (poses.length - 1);
            const p = poses[Math.round(s)],
                from = poses[Math.floor(s)],
                to = poses[Math.ceil(s)];
            const a = p[2],
                w = p[3],
                b = a + w;
            ctx.drawImage(cover, 0, 0, 512, 96, 0, 0, 512, 96);
            if (w) ctx.drawImage(ink, p[4], p[5], w, 96, a, 0, w, 96);
            if (b < 512) ctx.drawImage(ink, b, 2, 512 - b, 96, b, 0, 512 - b, 96);
            const fly = blend(t / 0.35),
                rest = blend((t - 1.87) / 0.39),
                u = fly * fly * (3 - 2 * fly),
                v = rest * rest * (3 - 2 * rest);
            const px = from[0] + (to[0] - from[0]) * (s % 1),
                py = from[1] + (to[1] - from[1]) * (s % 1);
            const x = (px / 512 - 0.5) * 66,
                y = (py / 512 - 0.5) * 74;
            const destX = 46.5 + x * 0.99 - y * 0.139,
                destY = 49 + x * 0.139 + y * 0.99;
            pen.style.width = 30 + 19 * v + "%";
            pen.style.left = (11 + (destX - 11) * u) * (1 - v) + 71 * v - 0.8 + "%";
            pen.style.top =
                (76 + (destY - 76) * u) * (1 - v) +
                79 * v -
                29.6 -
                v * 18.6 -
                12 * (Math.sin(pi * fly) + Math.sin(pi * rest)) +
                "%";
            pen.style.transform = "rotate(" + (-11 - 16 * v + py * 0.16 - 16 * (1 - u)) + "deg)";
            if (t < 2.26 && moving() && document.body.dataset.chapter === "start")
                frame = requestAnimationFrame(draw);
            else finish();
        }
        frame = requestAnimationFrame(draw);
    }
    const sceneEl = qs(".scene");
    sceneEl.onpointermove = (e) => {
        if (!moving() || e.pointerType !== "mouse") return;
        const r = sceneEl.getBoundingClientRect(),
            x = (e.clientX - r.left) / r.width - 0.5,
            y = (e.clientY - r.top) / r.height - 0.5;
        sceneEl.style.setProperty("--ry", x * 11 + "deg");
        sceneEl.style.setProperty("--rx", -y * 9 + "deg");
        $("compass").style.transform = "rotate(" + x * 8 + "deg)";
    };
    sceneEl.onpointerleave = () => {
        sceneEl.removeAttribute("style");
        $("compass").removeAttribute("style");
    };
    window.addEventListener("resize", () => {
        clearTimeout(timer);
        timer = setTimeout(landscape, 170);
    });
    $("again").onclick = animate;
    for (let i = 0; i < 35; i++) {
        const m = document.createElement("i");
        m.style.cssText =
            "left:" +
            rand() * 98 +
            "%;top:" +
            (rand() * 90 + 12) +
            "%;--lag:-" +
            rand() * 9 +
            "s;--time:" +
            (5 + rand() * 7) +
            "s";
        $("embers").append(m);
    }
    landscape();
    Promise.all([ink.decode(), cover.decode(), $("potSource").decode()]).then(() => {
        $("well").getContext("2d").drawImage($("potSource"), 0, 22, 176, 212, 1, 1, 176, 218);
        qs(".bannerArt").getContext("2d").drawImage(cover, 0, 0, 512, 96, 0, 0, 512, 96);
        animate();
    });
    new MutationObserver(landscape).observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-theme"]
    });
    return { landscape, animate, finish, moving };
})();
