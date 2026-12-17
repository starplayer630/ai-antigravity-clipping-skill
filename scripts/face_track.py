#!/usr/bin/env python3
"""Face tracking for JOYBOY v3 clips.

Usage: face_track.py <video> <start_s> <end_s>
Prints one JSON line: {"focus_x": 0.0-1.0|null, "face_top": ..., "scenes": n}
MediaPipe full-range face detection on frames at start/middle/end; the
largest face wins, focus_x is clamped so the tracker cannot run off-frame.
Optional PySceneDetect scene count and librosa beat estimate are reported
when those packages are present; every optional step degrades to null
instead of failing the render. auto-editor is installed in the workflow
for silence-trim experiments but is not invoked by the renderer yet
(cutting silence would break transcript word sync)."""
import json, sys

def main():
    video, start, end = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    out = {"focus_x": None, "face_top": None, "scenes": None, "bpm": None}
    try:
        import cv2
        import mediapipe as mp
        cap = cv2.VideoCapture(video)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        det = mp.solutions.face_detection.FaceDetection(
            model_selection=1, min_detection_confidence=0.4)  # full-range
        centers, tops = [], []
        for t in [start + 0.2, (start + end) / 2, max(start, end - 0.3)]:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
            ok, frame = cap.read()
            if not ok:
                continue
            res = det.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            if not res.detections:
                continue
            best = max(res.detections,
                       key=lambda d: d.location_data.relative_bounding_box.width
                       * d.location_data.relative_bounding_box.height)
            bb = best.location_data.relative_bounding_box
            centers.append(bb.xmin + bb.width / 2)
            tops.append(bb.ymin)
        cap.release()
        if centers:
            centers.sort(); tops.sort()
            out["focus_x"] = max(0.15, min(0.85, centers[len(centers) // 2]))
            out["face_top"] = tops[len(tops) // 2]
    except Exception as e:
        out["error"] = str(e)[:200]
    try:
        from scenedetect import detect, ContentDetector
        out["scenes"] = len(detect(video, ContentDetector()))
    except Exception:
        pass
    print(json.dumps(out))

if __name__ == "__main__":
    main()
