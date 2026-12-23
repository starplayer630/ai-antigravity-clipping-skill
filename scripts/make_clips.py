#!/usr/bin/env python3
"""Render vertical shorts from a clips.json edit list.

Usage:
  make_clips.py clips.json --transcript work/transcript.json --out out/
  make_clips.py clips.json --transcript work/transcript.json --out out/ --preview
  make_clips.py clips.json --out out/ --only 02

Captions are built from the transcript's word timings into an ASS file and
burned with ffmpeg's ass filter (libass). Without a transcript, only the
hook line is drawn. See references/output-specs.md for the clips.json format.

Multi-source batch projects: a clip may carry its own "source" (video file,
relative to clips.json) and its own "transcript" (path to a word-timings
JSON, relative to clips.json) or embedded "words" list. Clips without them
fall back to the top-level "video" and the --transcript argument.
"""
import argparse, json, os, re, subprocess, sys

W, H = 1080, 1920
TRAILING_WORDS = {"the", "a", "an", "of", "to"}

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd[:4])} ...")
    return r

def probe(path):
    out = run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", path]).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    num, den = v.get("avg_frame_rate", "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return int(v["width"]), int(v["height"]), fps

def ass_time(t):
    t = max(t, 0.0)
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def build_ass(clip, words, style, path):
    accent = style.get("accent", "#FFD43B").lstrip("#")
    accent_ass = f"&H00{accent[4:6]}{accent[2:4]}{accent[0:2]}"  # AABBGGRR from #RRGGBB
    per_line = int(style.get("words_per_line", 3))
    upper = bool(style.get("uppercase", False))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,64,&H00FFFFFF,{accent_ass},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,2,60,60,430,1
Style: Hook,DejaVu Sans,58,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,18,0,8,60,60,260,1
Style: Wm,DejaVu Sans,44,&H00FFFFFF,&H00FFFFFF,&H80222222,&H80222222,-1,0,0,0,100,100,0,0,3,16,0,8,60,60,170,1
Style: CapK,DejaVu Sans,76,&H0000FFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,7,0,2,60,60,500,1
Style: HookBig,DejaVu Sans,72,&H0000FFFF,&H0000FFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,8,0,8,60,60,350,1
Style: JoyHook,DejaVu Sans,66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,3,26,0,8,40,40,36,1
Style: JoyCap,DejaVu Sans,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,11,0,5,60,60,0,1
Style: JoyCapY,DejaVu Sans,96,&H0000FFE8,&H0000FFE8,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,11,0,5,60,60,0,1

Style: RerenderHook1,DejaVu Sans,132,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,68,100,0,0,1,7,3,5,40,40,0,1
Style: RerenderHook2,DejaVu Sans,132,&H0000E6FF,&H0000E6FF,&H00000000,&H00000000,-1,0,0,0,68,100,0,0,1,7,3,5,40,40,0,1
Style: RerenderCap,DejaVu Sans,124,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,90,100,0,0,1,7,3,5,50,50,0,1
Style: RerenderCapNeon,DejaVu Sans,124,&H0000E6FF,&H0000E6FF,&H00000000,&H00000000,-1,0,0,0,90,100,0,0,1,7,3,5,50,50,0,1
Style: NuwaChan,DejaVu Sans,40,&H00FFFFFF,&H00FFFFFF,&H002E9E3F,&H002E9E3F,-1,0,0,0,100,100,0,0,3,14,0,7,0,0,0,1
Style: NuwaCamp,DejaVu Sans,34,&H00FFFFFF,&H00FFFFFF,&H00222222,&H00222222,-1,0,0,0,100,100,0,0,3,12,0,9,0,0,0,1
Style: NuwaHook,DejaVu Sans,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,82,100,0,0,1,6,2,5,30,30,0,1
Style: NuwaHookMid,DejaVu Sans,104,&H0000E6FF,&H0000E6FF,&H000000C8,&H000000C8,-1,0,0,0,82,100,0,0,3,20,0,5,30,30,0,1
Style: NuwaCapK,DejaVu Sans,80,&H0000E6FF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,88,100,0,0,1,6,2,5,50,50,0,1
Style: NuwaFoot,DejaVu Sans,42,&H0040D060,&H0040D060,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,0,5,30,30,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    dur = clip["end"] - clip["start"]
    if style.get("nuwa_panel"):
        # NUWA PANEL (Panduan Clipper sample): hook 3 baris panel atas (baris
        # tengah kuning kotak merah), channel pil hijau kiri atas, kampanye
        # kanan atas, subtitle karaoke putih-kuning di panel hitam bawah.
        chan = str(style.get("handle", "@ClipperAdel")).replace("{", "").replace("}", "")
        camp = str(style.get("campaign_label", "FREECASH CHRISTMAS EXPRESS")).replace("{", "").replace("}", "")
        events.append(f"Dialogue: 4,{ass_time(0)},{ass_time(dur)},NuwaChan,,0,0,0,,{{\\an7\\pos(36,34)}}{chan}")
        events.append(f"Dialogue: 4,{ass_time(0)},{ass_time(dur)},NuwaCamp,,0,0,0,,{{\\an9\\pos(1044,38)}}{camp}")
        lines = [str(x).strip().upper().replace("{", "").replace("}", "") for x in (clip.get("hook_lines") or []) if str(x).strip()]
        if not lines and clip.get("hook"):
            lines = [str(clip["hook"]).upper()]
        for i, line in enumerate(lines[:3]):
            sty = "NuwaHookMid" if i == 1 else "NuwaHook"
            fs = 104 if i == 1 else (92 if len(line) <= 14 else 72)
            events.append(f"Dialogue: 4,{ass_time(0)},{ass_time(dur)},{sty},,0,0,0,,{{\\an5\\pos(540,{185 + i * 118})\\fs{fs}}}{line}")
        foot = str(style.get("footer_label", "Freecash Christmas Express")).replace("{", "").replace("}", "")
        events.append(f"Dialogue: 4,{ass_time(0)},{ass_time(dur)},NuwaFoot,,0,0,0,,{{\\an5\\pos(540,1840)}}{foot}")
        cw = [w for w in words if w["end"] > clip["start"] and w["start"] < clip["end"]]
        groups, cur = [], []
        for w in cw:
            if cur and (len(cur) >= 4 or w["start"] - cur[-1]["end"] > 0.35 or cur[-1]["word"].strip().endswith((".", "!", "?", ","))):
                groups.append(cur); cur = []
            cur.append(w)
        if cur:
            groups.append(cur)
        for g in groups:
            start = max(0.0, g[0]["start"] - clip["start"])
            end = max(start + 0.3, g[-1]["end"] - clip["start"])
            seg = []
            for j, w in enumerate(g):
                nxt = g[j + 1]["start"] if j + 1 < len(g) else w["end"]
                cs = max(1, int(round((nxt - w["start"]) * 100)))
                txt = w["word"].strip().replace(chr(92), "").replace("{", "").replace("}", "")
                seg.append(f"{{\\k{cs}}}{txt}")
            events.append(f"Dialogue: 5,{ass_time(start)},{ass_time(end)},NuwaCapK,,0,0,0,,{{\\an5\\pos(540,1650)}}{' '.join(seg)}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + chr(10).join(events) + chr(10))
        return
    if style.get("rerender_v2"):
        # RERENDER v2: hook dua baris 0-5s tanpa kotak + caption 1 kata spring pop
        opts = style.get("rerender_v2") if isinstance(style.get("rerender_v2"), dict) else {}
        raw_lines = opts.get("hook_lines") or style.get("hook_lines") or clip.get("hook_lines") or []
        if isinstance(raw_lines, str):
            raw_lines = re.split(r"[|\n]", raw_lines)
        lines = [str(x).strip().upper().replace("{", "").replace("}", "") for x in raw_lines if str(x).strip()]
        if not lines:
            hook = (clip.get("hook") or opts.get("hook") or style.get("hook") or "").upper()
            if "SANTA" in hook or not hook:
                lines = ["SANTA'S LAUNDRY", "WENT VERY WRONG"]
            else:
                parts = [p.strip() for p in re.split(r"[|\n]", hook) if p.strip()]
                if len(parts) >= 2:
                    lines = parts[:2]
                else:
                    wds = hook.split()
                    cut = (len(wds) + 1) // 2
                    lines = [" ".join(wds[:cut]), " ".join(wds[cut:])] if len(wds) > 2 else [hook]
        hook_end = min(dur, float(opts.get("hook_dur", style.get("hook_dur", style.get("hook_seconds", 5.0)))))
        for i, line in enumerate(lines[:2]):
            sty = "RerenderHook1" if i == 0 else "RerenderHook2"
            tag = (r"{\an5\pos(540,%d)\bord7\shad3\3c&H00000000&\1c%s}" % (205 + i * 115, r"&H00FFFFFF&" if i == 0 else r"&H0000E6FF&"))
            events.append(f"Dialogue: 3,{ass_time(0)},{ass_time(hook_end)},{sty},,0,0,0,,{tag}{line}")
        keywords = {str(k).upper().strip(".,!?") for k in (opts.get("caption_keywords") or style.get("caption_keywords") or clip.get("caption_keywords") or [])}
        keywords |= {"SANTA", "LAUNDRY", "WRONG", "FREECASH", "MONEY", "CASH", "FREE", "WIN", "WON", "PRIZE"}
        cw = [w for w in words if w["end"] > clip["start"] and w["start"] < clip["end"]]
        for i, w in enumerate(cw):
            txt = w["word"].strip().strip(".,!?").upper().replace(chr(92), "").replace("{", "").replace("}", "")
            if not txt:
                continue
            start = max(0.0, w["start"] - clip["start"] - 0.05)
            end = max(start + 0.12, w["end"] - clip["start"])
            if i + 1 < len(cw):
                end = min(max(end, start + 0.45), max(start + 0.12, cw[i + 1]["start"] - clip["start"]))
            key = txt.strip(".,!?$%")
            sty = "RerenderCapNeon" if key in keywords or any(ch.isdigit() for ch in txt) else "RerenderCap"
            fs = 124 if len(txt) <= 9 else max(80, int(1100 / len(txt)))
            pop = (r"{\an5\pos(540,1410)\fs%d\fscx70\fscy70\bord7\shad3\3c&H00000000&\1c%s" % (fs, r"&H0000E6FF&" if sty == "RerenderCapNeon" else r"&H00FFFFFF&") + r"\t(0,90,\fscx124\fscy124)\t(90,190,\fscx94\fscy94)\t(190,280,\fscx100\fscy100)}")
            events.append(f"Dialogue: 5,{ass_time(start)},{ass_time(end)},{sty},,0,0,0,,{pop}{txt}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + chr(10).join(events) + chr(10))
        return
    if style.get("joyboy_v3"):
        # JOYBOY v3: persistent top hook bar + one-word center pop captions
        hook = (clip.get("hook") or "").upper().replace("{", "").replace("}", "")
        if hook:
            events.append(f"Dialogue: 2,{ass_time(0)},{ass_time(dur)},JoyHook,,0,0,0,,{hook}")
        cw = [w for w in words if w["end"] > clip["start"] and w["start"] < clip["end"]]
        for i, w in enumerate(cw):
            txt = w["word"].strip().strip(".,!?").upper().replace("\\", "").replace("{", "").replace("}", "")
            if not txt:
                continue
            start = max(0.0, w["start"] - clip["start"])
            end = max(start + 0.12, w["end"] - clip["start"])
            if i + 1 < len(cw):
                end = min(end, max(start + 0.12, cw[i + 1]["start"] - clip["start"]))
            sty = "JoyCapY" if i % 2 else "JoyCap"
            pop = r"{\fscx55\fscy55\t(0,110,\fscx118\fscy118)\t(110,210,\fscx100\fscy100)}"
            events.append(f"Dialogue: 1,{ass_time(start)},{ass_time(end)},{sty},,0,0,0,,{pop}{txt}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + "\n".join(events) + "\n")
        return
    # word groups inside this clip
    cw = [w for w in words if w["end"] > clip["start"] and w["start"] < clip["end"]]
    groups, cur = [], []
    for w in cw:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            prev = cur[-1]["word"].strip()
            if len(cur) >= per_line or gap > 0.35 or prev.endswith((".", "!", "?", ",")):
                groups.append(cur); cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    # never end a group on an article/preposition when more words follow:
    # move that ONE word to the next group (checking once, not in a loop,
    # so the group before it does not get stripped word by word)
    fixed = []
    for i, g in enumerate(groups):
        if len(g) > 1 and i + 1 < len(groups) and g[-1]["word"].strip(".,!?").lower() in TRAILING_WORDS:
            groups[i + 1].insert(0, g.pop())
        fixed.append(g)
    for g in fixed:
        start = g[0]["start"] - clip["start"]; end = g[-1]["end"] - clip["start"]
        parts = []
        for w in g:
            txt = w["word"].strip()
            if upper:
                txt = txt.upper()
            txt = txt.replace("\\", "").replace("{", "").replace("}", "")
            parts.append(txt)
        if style.get("karaoke"):
            # word-by-word karaoke: upcoming white (Secondary), spoken fills yellow (Primary)
            seg = []
            for w, txt in zip(g, parts):
                cs = max(1, int(round((w["end"] - w["start"]) * 100)))
                seg.append(f"{{\\k{cs}}}{txt}")
            events.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},CapK,,0,0,0,,{' '.join(seg)}")
        else:
            events.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,{' '.join(parts)}")
    # watermark is drawn as a PNG pill overlay (emoji glyphs tofu in libass)
    if style.get("hook", True) and clip.get("hook"):
        hook = clip["hook"].upper().replace("{", "").replace("}", "")
        hstyle = "HookBig" if style.get("hook_big") else "Hook"
        hdur = 3.0 if style.get("hook_big") else 3.5
        events.append(f"Dialogue: 1,{ass_time(0)},{ass_time(min(hdur, dur))},{hstyle},,0,0,0,,{hook}")
        if dur > 40 and not style.get("hook_big"):
            mid = dur / 2
            events.append(f"Dialogue: 1,{ass_time(mid)},{ass_time(mid + 2)},{hstyle},,0,0,0,,{hook}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")

def make_pill(text, path):
    from PIL import Image, ImageDraw, ImageFont
    has_tree = "🎄" in text
    label = text.replace("🎄", "").strip()
    font = None
    for fp in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 46); break
    if font is None:
        font = ImageFont.load_default()
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = tmp.textlength(label, font=font)
    w, h = int(tw + (150 if has_tree else 70)), 92
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=46, fill=(25, 25, 25, 235))
    # little Christmas tree (Freecash pill only)
    cx = 52 if has_tree else -100
    d.polygon([(cx, 14), (cx - 24, 52), (cx + 24, 52)], fill=(34, 160, 70, 255))
    d.polygon([(cx, 34), (cx - 28, 72), (cx + 28, 72)], fill=(28, 140, 60, 255))
    d.rectangle([cx - 5, 72, cx + 5, 84], fill=(120, 72, 30, 255))
    d.ellipse([cx - 6, 6, cx + 6, 18], fill=(255, 210, 60, 255))
    d.text(((96 if has_tree else 36), h / 2), label, font=font, fill=(255, 255, 255, 255), anchor="lm")
    img.save(path)
    return path


def video_filter(clip, sw, sh, ass_path, style=None, pill_path=None, logo_path=None):
    mode = clip.get("reframe", "crop")
    focus = float(clip.get("focus_x", 0.5))
    if style and style.get("nuwa_panel"):
        # NUWA PANEL layout 1080x1920: panel hitam atas 0-470, video tengah
        # 470-1450 dibingkai garis merah atas + hijau bawah, panel hitam
        # bawah 1450-1920 untuk subtitle karaoke (tidak menutupi wajah).
        pre = clip.get("source_crop") or {}
        py = int(float(pre.get("y", 80)) * sh / 1080)
        ph = int(float(pre.get("h", 780)) * sh / 1080)
        ph = max(2, min(sh - py, ph)); ph -= ph % 2
        pw = int(ph * 1080 / 980); pw -= pw % 2
        pw = min(sw, pw)
        px = int(max(0, min(sw - pw, focus * sw - pw / 2)))
        punch = float((clip.get("punch_in") or {}).get("at", 14.6))
        zoom_amt = max(0.0, float((clip.get("punch_in") or {}).get("scale", 1.12)) - 1.0)
        zexpr = f"(1+{zoom_amt}*min(max((t-{punch})/0.4\\,0)\\,1))"
        vf = (f"[0:v]crop={pw}:{ph}:{px}:{py},"
              f"scale=w='trunc(1080*{zexpr}/2)*2':h='trunc(980*{zexpr}/2)*2':eval=frame,"
              f"crop=1080:980:(iw-1080)/2:(ih-980)/2,pad=1080:1920:0:470:black,"
              f"drawbox=x=0:y=462:w=1080:h=8:color=red:t=fill,"
              f"drawbox=x=0:y=1450:w=1080:h=8:color=green:t=fill[base]")
        if ass_path:
            esc = ass_path.replace(chr(92), chr(92) * 2).replace(":", chr(92) + ":").replace("'", chr(92) + "'")
            vf += f";[base]ass='{esc}'[vout]"
        else:
            vf += ";[base]null[vout]"
        return vf
    if style and style.get("rerender_v2"):
        # RERENDER v2: pre-crop donor overlay, bg blur+gradient, fg rapat, punch-in +14%
        opts = style.get("rerender_v2") if isinstance(style.get("rerender_v2"), dict) else {}
        dur = clip["end"] - clip["start"]
        punch_cfg = clip.get("punch_in") if isinstance(clip.get("punch_in"), dict) else {}
        punch = float(opts.get("punch_at", style.get("punch_at", clip.get("punch_at", punch_cfg.get("at", 20.0)))))
        zoom_amt = max(0.0, float(punch_cfg.get("scale", 1.14)) - 1.0)
        if punch >= dur:
            punch = max(0.0, dur - 3.85)
        pre = clip.get("source_crop") or opts.get("pre_crop") or style.get("pre_crop") or {}
        if not isinstance(pre, dict):
            pre = {}
        px = max(0, min(sw - 2, int(float(pre.get("x", 980)) * sw / 1920)))
        py = max(0, min(sh - 2, int(float(pre.get("y", 80)) * sh / 1080)))
        pw = max(2, min(sw - px, int(float(pre.get("w", 940)) * sw / 1920)))
        ph = max(2, min(sh - py, int(float(pre.get("h", 700)) * sh / 1080)))
        pw -= pw % 2
        # QA: buang overlay secret di atas sumber, geser crop ke bawah
        top_trim = int(ph * 0.18)
        py += top_trim
        ph -= top_trim
        ph -= ph % 2
        fw = int(ph * 0.82)
        fw -= fw % 2
        focus_x = 0.58  # QA: wajah utuh, focus_x 0.72 memotong kiri
        fx = max(0, min(pw - fw, int(float(focus_x) * sw - px - fw / 2))) if focus_x is not None else max(0, min(pw - fw, int(pw * 0.16)))
        fg_h = int(1080 * ph / fw)
        fg_h -= fg_h % 2
        zoom = f"(1+{zoom_amt:.3f}/(1+exp(-(t-{punch + 0.18:.2f})*10)))"
        grad = "".join(f",drawbox=x=0:y={i * 38}:w=iw:h=38:color=black@{0.12 * (1 - i / 10):.3f}:t=fill" for i in range(10))
        grad += "".join(f",drawbox=x=0:y=ih-{(i + 1) * 38}:w=iw:h=38:color=black@{0.12 * (1 - i / 10):.3f}:t=fill" for i in range(10))
        esc_ass = ass_path.replace(chr(92), chr(92) * 2).replace(":", chr(92) + ":").replace("'", chr(92) + "'") if ass_path else ""
        ass = f"ass='{esc_ass}'" if ass_path else "null"
        parts = [f"[0:v]crop={pw}:{ph}:{px}:{py},split=2[bg][fg]",
                 f"[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=30,eq=brightness=-0.25:saturation=0.72{grad}[bg2]",
                 f"[fg]crop={fw}:{ph}:{fx}:0,eq=brightness=0.06:contrast=1.15:saturation=1.18,unsharp=5:5:0.6:5:5:0.0,scale=w='trunc(1080*{zoom}/2)*2':h='trunc({fg_h}*{zoom}/2)*2':eval=frame,crop=w=1080:h={fg_h}:x='(iw-1080)*0.58':y='(ih-{fg_h})*0.30'[fg2]",
                 "[bg2][fg2]overlay=0:380[v1]"]
        last = "v1"
        if pill_path:
            esc = pill_path.replace(chr(92), chr(92) * 2).replace(":", chr(92) + ":").replace("'", chr(92) + "'")
            parts.append(f"movie='{esc}',scale=iw*0.58:-1[pill];[{last}][pill]overlay=(W-w)/2:1745[v2]")
            last = "v2"
        if logo_path:
            idx = 2 if pill_path else 1
            esc = logo_path.replace(chr(92), chr(92) * 2).replace(":", chr(92) + ":").replace("'", chr(92) + "'")
            parts.append(f"movie='{esc}',scale={int(style.get('logo_w', 760))}:-1[logo];[{last}][logo]overlay=(W-w)/2:1600[v3]")
            last = "v3"
        # urutan: bg gradient -> foreground -> pill -> ASS subtitles paling akhir, tanpa overlay sesudahnya
        parts.append(f"[{last}]{ass}[vout]")
        return ";".join(parts)
    if style and style.get("joyboy_v3"):
        # blurred same-video background; foreground cropped so the source
        # livestream overlay (bottom strip) falls outside the foreground,
        # face kept whole with headroom, slow zoom-out over first 5s.
        cw = int(min(sw, sh * 0.81)); cw -= cw % 2
        ch = int(sh * 0.80); ch -= ch % 2
        x = int(max(0, min(sw - cw, focus * sw - cw / 2)))
        vf = (f"[0:v]split=2[bg][fg];"
              f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"gblur=sigma=45,eq=brightness=-0.18[bg2];"
              f"[fg]crop={cw}:{ch}:{x}:0,"
              f"scale=w='trunc(1080*(1.18-0.18*min(t\\,5)/5)/2)*2':h=1330:eval=frame,"
              f"crop=1080:1330:(iw-1080)*{focus}:(ih-1330)/2[fg2];"
              f"[bg2][fg2]overlay=(W-w)/2:330[base]")
        base = "base"
        if pill_path:
            esc = pill_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            vf += f";movie='{esc}',scale=iw*0.62:-1[pill];[{base}][pill]overlay=(W-w)/2:196[pilled]"
            base = "pilled"
        if logo_path:
            # Campaign logo/banner PNG, undistorted, full duration, in the
            # blurred bottom zone so it never covers faces/subject.
            esc = logo_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            lw = int((style or {}).get("logo_w", 920))
            ly = int((style or {}).get("logo_y", 1620))
            vf += f";movie='{esc}',scale={lw}:-1[logo];[{base}][logo]overlay=(W-w)/2:{ly}[logoed]"
            base = "logoed"
        if ass_path:
            esc = ass_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            vf += f";[{base}]ass='{esc}'[vout]"
        else:
            vf += f";[{base}]null[vout]"
        return vf
    if mode == "fit":
        vf = (f"[0:v]split=2[bg][fg];"
              f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"gblur=sigma=40,eq=brightness=-0.25[bg2];"
              f"[fg]scale={W}:-2[fg2];"
              f"[bg2][fg2]overlay=(W-w)/2:(H-h)/2[base]")
    else:
        ratio = 9 / 16
        if sw / sh > ratio:  # landscape: crop width
            cw = int(sh * ratio); cw -= cw % 2
            ch = sh
            x = int(max(0, min(sw - cw, focus * (sw - cw))))
            y = 0
        else:  # portrait / square: crop height
            cw = sw
            ch = int(sw / ratio); ch -= ch % 2
            if ch > sh:
                ch, cw = sh, int(sh * ratio); cw -= cw % 2
                x = int(max(0, min(sw - cw, focus * (sw - cw)))); y = 0
            else:
                x, y = 0, (sh - ch) // 2
        vf = f"[0:v]crop={cw}:{ch}:{x}:{y},scale={W}:{H}[base]"
    zoom = float(clip.get("zoom", 1) or 1)
    if zoom > 1:
        vf += (f";[base]crop=iw/{zoom}:ih/{zoom}:"
               f"(iw-iw/{zoom})*{focus}:(ih-ih/{zoom})*0.35,scale={W}:{H}[zoomed]")
        base = "zoomed"
    else:
        base = "base"
    if style and style.get("bottom_bar"):
        vf += (f";[{base}]drawbox=x=0:y=0:w=1080:h=150:color=black:t=fill,"
               f"drawbox=x=0:y=1450:w=1080:h=470:color=black:t=fill[bar]")
        base = "bar"
    if pill_path:
        esc = pill_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        vf += f";movie='{esc}'[pill];[{base}][pill]overlay=(W-w)/2:165[pilled]"
        base = "pilled"
    if ass_path:
        esc = ass_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        vf += f";[{base}]ass='{esc}'[vout]"
    else:
        vf += f";[{base}]null[vout]"
    return vf

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips")
    ap.add_argument("--transcript", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true", help="only write preview-XX.jpg frames, no renders")
    ap.add_argument("--only", default=None, help="render only this clip id")
    ap.add_argument("--best", action="store_true", help="slower, slightly smaller encode")
    a = ap.parse_args()

    base = os.path.dirname(os.path.abspath(a.clips))
    spec = json.load(open(a.clips, encoding="utf-8"))

    def resolve(p):
        return p if os.path.isabs(p) else os.path.join(base, p)

    video = resolve(spec["video"]) if spec.get("video") else None
    style = spec.get("style", {})
    words = []
    if a.transcript and os.path.exists(a.transcript):
        words = json.load(open(a.transcript, encoding="utf-8")).get("words", [])
    os.makedirs(a.out, exist_ok=True)
    probe_cache = {}

    def probe_cached(path):
        if path not in probe_cache:
            probe_cache[path] = probe(path)
        return probe_cache[path]

    manifest = {"source": os.path.basename(video) if video else "multi-source", "clips": []}
    previews = []

    for clip in spec["clips"]:
        cid = str(clip["id"])
        if a.only and cid != a.only:
            continue
        clip_video = resolve(clip["source"]) if clip.get("source") else video
        if not clip_video:
            raise SystemExit(f"clip {cid}: no source and no top-level video")
        sw, sh, fps = probe_cached(clip_video)
        if clip.get("words") is not None:
            clip_words = clip["words"]
        elif clip.get("transcript"):
            tp = resolve(clip["transcript"])
            clip_words = json.load(open(tp, encoding="utf-8")).get("words", []) if os.path.exists(tp) else []
        else:
            clip_words = words
        dur = float(clip["end"]) - float(clip["start"])
        ass_path = None
        tmp_ass = os.path.join(a.out, f".clip-{cid}.ass")
        if clip_words or clip.get("hook") or style.get("watermark") or clip.get("watermark") or style.get("rerender_v2"):
            build_ass(clip, clip_words, style, tmp_ass)
            print(f"ASS {cid}: {len(clip_words)} transcript words")
            ass_path = os.path.abspath(tmp_ass)
        rv_opts = style.get("rerender_v2") if isinstance(style.get("rerender_v2"), dict) else {}
        if style.get("rerender_v2"):
            pill_text = rv_opts.get("pill_text") or style.get("pill_text") or clip.get("pill_text") or "FREECASH • @ClipperAdel"
        pill_path = None
        wm = clip.get("watermark") or style.get("watermark")
        if wm or style.get("rerender_v2"):
            pill_text = wm if wm and not style.get("rerender_v2") else pill_text
            if style.get("joyboy_v3") and style.get("handle"):
                pill_text = f"{wm}  {style['handle']}"
            pill_path = os.path.abspath(os.path.join(a.out, f".pill-{cid}.png"))
            make_pill(pill_text, pill_path)
        logo_path = None
        if style.get("logo_file"):
            lp = style["logo_file"]
            logo_path = os.path.abspath(lp if os.path.isabs(lp) else os.path.join(base, lp))
        vf = video_filter(clip, sw, sh, ass_path, style, pill_path, logo_path)

        if a.preview:
            frames = []
            for j, frac in enumerate([0.05, 0.5, 0.95]):
                fp = os.path.join(a.out, f".prev-{cid}-{j}.jpg")
                run(["ffmpeg", "-y", "-ss", str(clip["start"] + dur * frac), "-i", clip_video,
                     "-filter_complex", vf + ";[vout]scale=360:640[vprev]",
                     "-map", "[vprev]", "-frames:v", "1", fp])
                frames.append(fp)
            from PIL import Image
            imgs = [Image.open(f) for f in frames]
            sheet = Image.new("RGB", (360 * len(imgs), 640), "black")
            for j, im in enumerate(imgs):
                sheet.paste(im, (360 * j, 0))
            pv = os.path.join(a.out, f"preview-{cid}.jpg")
            sheet.save(pv, quality=88)
            previews.append(pv)
            for f in frames:
                os.remove(f)
            print(f"preview {cid}: {pv}")
            continue

        out_file = os.path.join(a.out, f"clip-{cid}.mp4")
        preset = "slow" if a.best else "medium"
        # No background music in any style (papa, 17 Dec 2026): original
        # dialogue only, loudness-normalized.
        if style.get("rerender_v2"):
            # dialog loudnorm -14 LUFS tanpa musik + 1 pop sintesis ffmpeg di punchline
            punch = float(rv_opts.get("sfx_pop_at", style.get("sfx_pop_at", rv_opts.get("punch_at", style.get("punch_at", clip.get("punch_at", 20.0))))))
            if punch >= dur:
                punch = max(0.0, dur - 3.85)
            audio = (f";[0:a]highpass=f=80,loudnorm=I=-14:TP=-1:LRA=11,aresample=48000,aformat=channel_layouts=stereo[dlg];"
                     f"aevalsrc=exprs='0.35*sin(2*PI*520*t)*exp(-20*t)':s=48000:d=0.3,pan=stereo|c0=c0|c1=c0,adelay={int(punch * 1000)}|{int(punch * 1000)}[pop];"
                     f"[dlg][pop]amix=inputs=2:duration=first:dropout_transition=0,volume=2.0,alimiter=limit=0.89,"
                     f"afade=t=in:st=0:d=0.01,afade=t=out:st={max(dur - 0.02, 0):.2f}:d=0.01[aout]")
        else:
            audio = (f";[0:a]highpass=f=80,loudnorm=I=-14:TP=-1:LRA=11,"
                 f"afade=t=in:st=0:d=0.01,afade=t=out:st={max(dur - 0.02, 0):.2f}:d=0.01[aout]")
        run(["ffmpeg", "-y", "-ss", str(clip["start"]), "-i", clip_video,
             "-filter_complex", vf + audio,
             "-map", "[vout]", "-map", "[aout]", "-t", str(dur),
             "-c:v", "libx264", "-profile:v", "high", "-preset", preset, "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-ar", "48000",
             "-movflags", "+faststart", out_file])
        # contact-sheet frame from the rendered clip
        fp = os.path.join(a.out, f".sheet-{cid}.jpg")
        run(["ffmpeg", "-y", "-ss", "1", "-i", out_file, "-frames:v", "1", "-vf", "scale=270:480", fp])
        previews.append(fp)
        warnings = []
        if style.get("joyboy_v3") and not 14 <= dur <= 20:
            warnings.append("JOYBOY v3 duration outside 14-20 seconds")
        if dur < 15:
            warnings.append("clip is under 15 seconds")
        if dur > 60:
            warnings.append("clip is over 60 seconds - keep at 60 or less when any music or footage is not the user's own")
        manifest["clips"].append({
            "id": cid, "file": os.path.basename(out_file), "source": os.path.basename(clip_video),
            "duration_s": round(dur, 1),
            "size_bytes": os.path.getsize(out_file), "hook": clip.get("hook", ""),
            "title": clip.get("title", ""), "caption": clip.get("caption", ""),
            "warnings": warnings})
        print(f"rendered {cid}: {out_file} ({dur:.1f}s)")

    if previews:
        from PIL import Image
        imgs = [Image.open(p) for p in previews if os.path.exists(p)]
        if imgs:
            w0, h0 = imgs[0].size
            sheet = Image.new("RGB", (w0 * len(imgs), h0), "black")
            for j, im in enumerate(imgs):
                sheet.paste(im.resize((w0, h0)), (w0 * j, 0))
            sheet.save(os.path.join(a.out, "contact-sheet.jpg"), quality=88)
            print("contact sheet:", os.path.join(a.out, "contact-sheet.jpg"))
        for p in previews:
            if os.path.basename(p).startswith(".sheet-"):
                os.remove(p)
    if not a.preview:
        with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=1)
        print("manifest:", os.path.join(a.out, "manifest.json"))

if __name__ == "__main__":
    main()
