import cv2, socket, threading, time, csv, os, sys, random
import numpy as np
from collections import deque
from pathlib import Path
from datetime import datetime
from tkinter import Tk, filedialog, simpledialog
import glob

# ========= CONFIG =========
HOST, PORT = "127.0.0.1", 4242
MIN_DURATION = 5   # minimum image display time (seconds)
MAX_DURATION = 45  # maximum image display time (seconds)
TIMELINE_MIN = 0   # timeline minimum value
TIMELINE_MAX = 60  # timeline maximum value
# ==========================

def select_image_folder():
    """Use tkinter to select folder containing images"""
    root = Tk()
    root.withdraw()
    folder = filedialog.askdirectory(title="Select folder containing images (jpg/jpeg/png)")
    root.destroy()
    return folder

def get_participant_id():
    """Get participant ID via dialog"""
    root = Tk()
    root.withdraw()
    pid = simpledialog.askstring("Participant ID", "Enter Participant ID:", initialvalue="001")
    root.destroy()
    return pid if pid else "001"

def get_image_files(folder):
    """Get all image files from folder"""
    extensions = ['*.jpg', '*.jpeg', '*.png', '*.JPG', '*.JPEG', '*.PNG']
    files = []
    for ext in extensions:
        files.extend(glob.glob(os.path.join(folder, ext)))
    # Remove duplicates (case-insensitive on Windows)
    files = list(set([os.path.abspath(f) for f in files]))
    return sorted(files)

# ---------- GAZEPOINT ----------
def send(sock, cmd): 
    sock.sendall((cmd + "\r\n").encode())

# Initialize connection
gp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    gp.connect((HOST, PORT))
except:
    print(f"ERROR: Could not connect to Gazepoint at {HOST}:{PORT}")
    print("Make sure Gazepoint Control is running and the API server is enabled.")
    sys.exit(1)

# Enable OpenGaze streams
for cmd in [
    '<SET ID="ENABLE_SEND_TIME" STATE="1" />',
    '<SET ID="ENABLE_SEND_TIME_TICK" STATE="1" />',
    '<SET ID="ENABLE_SEND_POG_BEST" STATE="1" />',
    '<SET ID="ENABLE_SEND_POG_LEFT" STATE="1" />',
    '<SET ID="ENABLE_SEND_POG_RIGHT" STATE="1" />',
    '<SET ID="ENABLE_SEND_PUPIL_LEFT" STATE="1" />',
    '<SET ID="ENABLE_SEND_PUPIL_RIGHT" STATE="1" />',
    '<SET ID="ENABLE_SEND_EYE_LEFT" STATE="1" />',
    '<SET ID="ENABLE_SEND_EYE_RIGHT" STATE="1" />',
    '<SET ID="ENABLE_SEND_DATA" STATE="1" />',
    '<SET ID="ENABLE_SEND_GSR" STATE="1" />',
    '<SET ID="ENABLE_SEND_HR" STATE="1" />',
    '<SET ID="ENABLE_SEND_HR_PULSE" STATE="1" />',
    '<SET ID="ENABLE_SEND_DIAL" STATE="1" />'
]:
    send(gp, cmd)

gaze = dict(
    TIME=0.0, TIME_TICK=0.0,
    LPOGX=0.5, LPOGY=0.5, LPOGV=0,
    RPOGX=0.5, RPOGY=0.5, RPOGV=0,
    BPOGX=0.5, BPOGY=0.5, BPOGV=0,
    LPD_px=0.0, RPD_px=0.0,
    LPUPILD_m=0.0, RPUPILD_m=0.0,
    LPUPILV=0, RPUPILV=0,
    GSR=0.0, GSRV=0,
    HR=0.0, HRV=0,
    HRP=0.0,
    DIAL=0.0, DIALV=0
)
_run_gaze = True
gaze_queue = deque()

def _f(s, key):
    if key in s:
        try: return float(s.split(f'{key}="')[1].split('"')[0])
        except: return None
    return None

def gaze_loop():
    buf = b""
    while _run_gaze:
        try:
            chunk = gp.recv(4096)
            if not chunk: break
            buf += chunk
            while b"\r\n" in buf:
                line, buf = buf.split(b"\r\n", 1)
                s = line.decode(errors="ignore")
                if "<REC" not in s: continue

                v = _f(s,"TIME");        gaze["TIME"]      = v if v is not None else gaze["TIME"]
                v = _f(s,"TIME_TICK");   gaze["TIME_TICK"] = v if v is not None else gaze["TIME_TICK"]
                v = _f(s,"BPOGX");       gaze["BPOGX"]     = v if v is not None else gaze["BPOGX"]
                v = _f(s,"BPOGY");       gaze["BPOGY"]     = v if v is not None else gaze["BPOGY"]
                v = _f(s,"BPOGV");       gaze["BPOGV"]     = int(v) if v is not None else gaze["BPOGV"]
                v = _f(s,"LPOGX");       gaze["LPOGX"]     = v if v is not None else gaze["LPOGX"]
                v = _f(s,"LPOGY");       gaze["LPOGY"]     = v if v is not None else gaze["LPOGY"]
                v = _f(s,"LPOGV");       gaze["LPOGV"]     = int(v) if v is not None else gaze["LPOGV"]
                v = _f(s,"RPOGX");       gaze["RPOGX"]     = v if v is not None else gaze["RPOGX"]
                v = _f(s,"RPOGY");       gaze["RPOGY"]     = v if v is not None else gaze["RPOGY"]
                v = _f(s,"RPOGV");       gaze["RPOGV"]     = int(v) if v is not None else gaze["RPOGV"]
                v = _f(s,"LPD");         gaze["LPD_px"]    = v if v is not None else gaze["LPD_px"]
                v = _f(s,"RPD");         gaze["RPD_px"]    = v if v is not None else gaze["RPD_px"]
                v = _f(s,"LPUPILD");     gaze["LPUPILD_m"] = v if v is not None else gaze["LPUPILD_m"]
                v = _f(s,"RPUPILD");     gaze["RPUPILD_m"] = v if v is not None else gaze["RPUPILD_m"]
                v = _f(s,"LPUPILV");     gaze["LPUPILV"]   = int(v) if v is not None else gaze["LPUPILV"]
                v = _f(s,"RPUPILV");     gaze["RPUPILV"]   = int(v) if v is not None else gaze["RPUPILV"]
                v = _f(s,"GSR");         gaze["GSR"]       = v if v is not None else gaze["GSR"]
                v = _f(s,"GSRV");        gaze["GSRV"]      = int(v) if v is not None else gaze["GSRV"]
                v = _f(s,"HR");          gaze["HR"]        = v if v is not None else gaze["HR"]
                v = _f(s,"HRV");         gaze["HRV"]       = int(v) if v is not None else gaze["HRV"]
                v = _f(s,"HRP");         gaze["HRP"]       = v if v is not None else gaze["HRP"]
                v = _f(s,"DIAL");        gaze["DIAL"]      = v if v is not None else gaze["DIAL"]
                v = _f(s,"DIALV");       gaze["DIALV"]     = int(v) if v is not None else gaze["DIALV"]

                gaze_queue.append({
                    "ts": time.time(),
                    "TIME": gaze["TIME"], "TIME_TICK": gaze["TIME_TICK"],
                    "LPOGX": gaze["LPOGX"], "LPOGY": gaze["LPOGY"], "LPOGV": gaze["LPOGV"],
                    "RPOGX": gaze["RPOGX"], "RPOGY": gaze["RPOGY"], "RPOGV": gaze["RPOGV"],
                    "BPOGX": gaze["BPOGX"], "BPOGY": gaze["BPOGY"], "BPOGV": gaze["BPOGV"],
                    "LPD_px": gaze["LPD_px"], "RPD_px": gaze["RPD_px"],
                    "LPUPILD_m": gaze["LPUPILD_m"], "RPUPILD_m": gaze["RPUPILD_m"],
                    "LPUPILV": gaze["LPUPILV"], "RPUPILV": gaze["RPUPILV"],
                    "GSR": gaze["GSR"], "GSRV": gaze["GSRV"],
                    "HR": gaze["HR"], "HRV": gaze["HRV"], "HRP": gaze["HRP"],
                    "DIAL": gaze["DIAL"], "DIALV": gaze["DIALV"]
                })
        except Exception:
            break

threading.Thread(target=gaze_loop, daemon=True).start()

# ---------- CALIBRATION ----------
def start_calibration():
    try:
        send(gp, '<SET ID="CALIBRATE_SHOW" STATE="1" />')
        send(gp, '<SET ID="CALIBRATE_START" STATE="1" />')
        print("Calibration started via OpenGaze.")
    except Exception as e:
        print("Calibration error:", e)

# ---------- UI HELPERS ----------
def draw_overlay(img, w, h):
    """Draw gaze overlay on image"""
    if gaze["BPOGV"] == 1:
        bx, by = int(gaze["BPOGX"]*w), int(gaze["BPOGY"]*h)
        cv2.circle(img, (bx,by), 20, (0,255,0), 3)

def draw_pupil_hud(img):
    """Draw pupil diameter HUD"""
    lp_mm = gaze["LPUPILD_m"]*1000 if gaze["LPUPILD_m"]>0 else None
    rp_mm = gaze["RPUPILD_m"]*1000 if gaze["RPUPILD_m"]>0 else None
    def fmt_mm(val): return f"{val:.2f}mm" if isinstance(val,(int,float)) else "—"
    ltxt, rtxt = fmt_mm(lp_mm), fmt_mm(rp_mm)
    bar_w, bar_h = 340, 28
    cv2.rectangle(img, (20, 20), (20+bar_w, 20+bar_h), (0,0,0), -1)
    cv2.putText(img, f"L {ltxt}   |   R {rtxt}", (28, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2, cv2.LINE_AA)

def draw_instructions(w, h):
    """Draw instruction screen"""
    img = np.zeros((h,w,3), dtype=np.uint8)
    
    lines = [
        "Time Perception Task with Eye Tracking",
        "",
        "You will see a series of images.",
        "Each image will stay on screen for a brief time.",
        "",
        "After each image, you'll see a timeline from 0-60 seconds.",
        "Move the mouse, then CLICK where you think the display time falls.",
        "A marker will show your selection briefly.",
        "",
        "Your eye movements will be tracked throughout.",
        "",
        "Press SPACE to begin, ESC to quit, C to calibrate"
    ]
    
    y_start = int(h * 0.25)
    for i, line in enumerate(lines):
        y_pos = y_start + i * 40
        cv2.putText(img, line, (int(w*0.15), y_pos),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2, cv2.LINE_AA)
    
    return img

def draw_thank_you(w, h):
    """Draw thank you screen"""
    img = np.zeros((h,w,3), dtype=np.uint8)
    cv2.putText(img, "Thank you for your participation!", (int(w*0.2), int(h*0.5)),
               cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255,255,255), 3, cv2.LINE_AA)
    return img

def show_image_centered(img_path, w, h, duration):
    """Display image centered on black background for specified duration"""
    # Load image
    img = cv2.imread(img_path)
    if img is None:
        print(f"Warning: Could not load {img_path}")
        return None
    
    # Calculate aspect-ratio preserving dimensions
    img_h, img_w = img.shape[:2]
    img_aspect = img_w / img_h
    screen_aspect = w / h
    
    if img_aspect > screen_aspect:
        new_w = w
        new_h = int(w / img_aspect)
    else:
        new_h = h
        new_w = int(h * img_aspect)
    
    # Resize image
    resized = cv2.resize(img, (new_w, new_h))
    
    # Create black canvas and center image
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    y_offset = (h - new_h) // 2
    x_offset = (w - new_w) // 2
    canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
    
    return canvas

def draw_timeline(w, h, min_val, max_val, mouse_x=None, show_marker=False, click_x=None):
    """Draw interactive timeline for duration estimation"""
    img = np.zeros((h,w,3), dtype=np.uint8)
    
    # Instructions
    cv2.putText(img, "Move the mouse, then CLICK on the line to indicate", 
               (int(w*0.15), int(h*0.25)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2, cv2.LINE_AA)
    cv2.putText(img, "how long the image was shown (in seconds)", 
               (int(w*0.15), int(h*0.30)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2, cv2.LINE_AA)
    
    # Timeline coordinates
    left = int(w * 0.1)
    right = int(w * 0.9)
    y_line = int(h * 0.6)
    
    # Draw main line
    cv2.line(img, (left, y_line), (right, y_line), (255,255,255), 4)
    
    # Draw tick marks and labels
    for val in range(min_val, max_val+1, 5):
        x_tick = left + int((val - min_val) / (max_val - min_val) * (right - left))
        cv2.line(img, (x_tick, y_line-20), (x_tick, y_line+20), (255,255,255), 3)
        cv2.putText(img, str(val), (x_tick-15, y_line+45), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2, cv2.LINE_AA)
    
    # Draw live cursor marker (only after movement)
    if show_marker and mouse_x is not None:
        mx_clamped = max(left, min(right, mouse_x))
        cv2.line(img, (mx_clamped, y_line-40), (mx_clamped, y_line+40), (255,255,255), 2)
    
    # Draw X at click location
    if click_x is not None:
        cx = max(left, min(right, click_x))
        x_size = 15
        cv2.line(img, (cx-x_size, y_line-x_size), (cx+x_size, y_line+x_size), (0,0,255), 4)
        cv2.line(img, (cx-x_size, y_line+x_size), (cx+x_size, y_line-x_size), (0,0,255), 4)
    
    return img, left, right, y_line

# ---------- MAIN PROGRAM ----------
def main():
    # Setup
    participant = get_participant_id()
    if not participant:
        print("No participant ID provided. Exiting.")
        sys.exit(0)
    
    img_folder = select_image_folder()
    if not img_folder:
        print("No folder selected. Exiting.")
        sys.exit(0)
    
    image_files = get_image_files(img_folder)
    if not image_files:
        print("No image files found in selected folder.")
        sys.exit(0)
    
    print(f"Found {len(image_files)} images")
    
    # Randomize order and generate random durations
    random.shuffle(image_files)
    durations = [random.uniform(MIN_DURATION, MAX_DURATION) for _ in image_files]
    
    # Setup output directory
    parent_dir = os.path.dirname(img_folder)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(parent_dir, f"participant_{participant}_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)
    
    # Setup window
    WIN = "Time Perception Task"
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(WIN, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    
    # Get screen dimensions
    dummy = np.zeros((100,100,3), dtype=np.uint8)
    cv2.imshow(WIN, dummy)
    cv2.waitKey(1)
    
    # Use typical fullscreen resolution (adjust if needed)
    w, h = 1920, 1080
    
    # Show instructions
    instr_img = draw_instructions(w, h)
    cv2.imshow(WIN, instr_img)
    
    while True:
        key = cv2.waitKey(10) & 0xFF
        if key == 27:  # ESC
            print("Exiting.")
            cv2.destroyAllWindows()
            gp.close()
            sys.exit(0)
        elif key == ord('c'):  # Calibrate
            start_calibration()
        elif key == 32:  # SPACE
            break
    
    # Setup CSV files
    gaze_csv = os.path.join(output_dir, f"TimeEst_{participant}_{timestamp}_gaze.csv")
    summary_csv = os.path.join(output_dir, f"TimeEst_{participant}_{timestamp}_summary.csv")
    
    csv_f = open(gaze_csv, "w", newline="", encoding="utf-8")
    wr = csv.writer(csv_f)
    wr.writerow([
        "PARTICIPANT","TRIAL","IMAGE_NAME","PHASE","TIME_s","TIME_TICK",
        "LPOGX","LPOGY","LPOGV",
        "RPOGX","RPOGY","RPOGV",
        "BPOGX","BPOGY","BPOGV",
        "LPD_px","RPD_px","LPUPIL_mm","RPUPIL_mm","LPUPILV","RPUPILV",
        "GSR_ohm","GSRV","HR_bpm","HRV","HRP","DIAL","DIALV"
    ])
    
    summary_data = []
    
    # Main trial loop
    for trial_idx, (img_path, duration) in enumerate(zip(image_files, durations)):
        img_name = os.path.basename(img_path)
        print(f"\nTrial {trial_idx+1}/{len(image_files)}: {img_name} ({duration:.1f}s)")
        
        gaze_queue.clear()
        
        # === IMAGE PRESENTATION PHASE ===
        canvas = show_image_centered(img_path, w, h, duration)
        if canvas is None:
            continue
        
        t0 = time.time()
        t_start = t0
        
        while time.time() - t_start < duration:
            # Collect gaze data during image presentation
            while gaze_queue:
                s = gaze_queue.popleft()
                t_rel = s["ts"] - t0
                lp_mm = s["LPUPILD_m"]*1000 if s["LPUPILD_m"]>0 else ""
                rp_mm = s["RPUPILD_m"]*1000 if s["RPUPILD_m"]>0 else ""
                
                wr.writerow([
                    participant, trial_idx+1, img_name, "IMAGE", round(t_rel,6), s["TIME_TICK"],
                    s["LPOGX"], s["LPOGY"], s["LPOGV"],
                    s["RPOGX"], s["RPOGY"], s["RPOGV"],
                    s["BPOGX"], s["BPOGY"], s["BPOGV"],
                    s["LPD_px"], s["RPD_px"],
                    round(lp_mm,3) if lp_mm!="" else "",
                    round(rp_mm,3) if rp_mm!="" else "",
                    s["LPUPILV"], s["RPUPILV"],
                    s["GSR"], s["GSRV"], s["HR"], s["HRV"], s["HRP"], s["DIAL"], s["DIALV"]
                ])
            
            cv2.imshow(WIN, canvas)
            
            key = cv2.waitKey(10) & 0xFF
            if key == 27:  # ESC to exit early
                print("Stopped early by user.")
                csv_f.close()
                cv2.destroyAllWindows()
                gp.close()
                sys.exit(0)
        
        actual_duration = time.time() - t_start
        
        # Small delay before timeline
        time.sleep(0.2)
        
        # === TIMELINE ESTIMATION PHASE ===
        mouse_moved = False
        initial_mouse_x = None
        clicked = False
        click_x = None
        estimated_seconds = None
        
        timeline_start = time.time()
        
        def mouse_callback(event, x, y, flags, param):
            nonlocal mouse_moved, initial_mouse_x, clicked, click_x, estimated_seconds
            
            if initial_mouse_x is None:
                initial_mouse_x = x
            
            if abs(x - initial_mouse_x) > 5:
                mouse_moved = True
            
            if event == cv2.EVENT_LBUTTONDOWN and not clicked:
                clicked = True
                click_x = x
                
                # Calculate estimated time
                left, right = int(w * 0.1), int(w * 0.9)
                x_clamped = max(left, min(right, x))
                estimated_seconds = TIMELINE_MIN + (x_clamped - left) / (right - left) * (TIMELINE_MAX - TIMELINE_MIN)
        
        cv2.setMouseCallback(WIN, mouse_callback)
        
        while not clicked:
            # Collect gaze data during timeline
            while gaze_queue:
                s = gaze_queue.popleft()
                t_rel = s["ts"] - t0
                lp_mm = s["LPUPILD_m"]*1000 if s["LPUPILD_m"]>0 else ""
                rp_mm = s["RPUPILD_m"]*1000 if s["RPUPILD_m"]>0 else ""
                
                wr.writerow([
                    participant, trial_idx+1, img_name, "TIMELINE", round(t_rel,6), s["TIME_TICK"],
                    s["LPOGX"], s["LPOGY"], s["LPOGV"],
                    s["RPOGX"], s["RPOGY"], s["RPOGV"],
                    s["BPOGX"], s["BPOGY"], s["BPOGV"],
                    s["LPD_px"], s["RPD_px"],
                    round(lp_mm,3) if lp_mm!="" else "",
                    round(rp_mm,3) if rp_mm!="" else "",
                    s["LPUPILV"], s["RPUPILV"],
                    s["GSR"], s["GSRV"], s["HR"], s["HRV"], s["HRP"], s["DIAL"], s["DIALV"]
                ])
            
            current_pos = cv2.getWindowImageRect(WIN)
            mouse_x = cv2.getMousePosition(WIN)[0] if hasattr(cv2, 'getMousePosition') else None
            
            timeline_img, left, right, y_line = draw_timeline(
                w, h, TIMELINE_MIN, TIMELINE_MAX, 
                mouse_x=mouse_x, 
                show_marker=mouse_moved,
                click_x=None
            )
            
            cv2.imshow(WIN, timeline_img)
            
            key = cv2.waitKey(10) & 0xFF
            if key == 27:
                print("Stopped early by user.")
                csv_f.close()
                cv2.destroyAllWindows()
                gp.close()
                sys.exit(0)
        
        # Show X marker for 2 seconds
        timeline_img_with_x, left, right, y_line = draw_timeline(
            w, h, TIMELINE_MIN, TIMELINE_MAX,
            mouse_x=None,
            show_marker=False,
            click_x=click_x
        )
        cv2.imshow(WIN, timeline_img_with_x)
        time.sleep(2.0)
        
        # Clear screen
        black_screen = np.zeros((h,w,3), dtype=np.uint8)
        cv2.imshow(WIN, black_screen)
        cv2.waitKey(100)
        
        # Save summary data
        summary_data.append({
            'ParticipantID': participant,
            'Trial': trial_idx + 1,
            'DateTimeISO': datetime.now().isoformat(),
            'ImageName': img_name,
            'ActualDurationSec': round(actual_duration, 3),
            'EstimatedDurationSec': round(estimated_seconds, 3) if estimated_seconds else ''
        })
        
        print(f"  Actual: {actual_duration:.2f}s, Estimated: {estimated_seconds:.2f}s" if estimated_seconds else "")
    
    # Thank you screen
    thanks_img = draw_thank_you(w, h)
    cv2.imshow(WIN, thanks_img)
    cv2.waitKey(2000)
    
    # Cleanup
    csv_f.close()
    
    # Write summary CSV
    with open(summary_csv, 'w', newline='', encoding='utf-8') as f:
        if summary_data:
            writer = csv.DictWriter(f, fieldnames=summary_data[0].keys())
            writer.writeheader()
            writer.writerows(summary_data)
    
    cv2.destroyAllWindows()
    _run_gaze = False
    try: gp.close()
    except: pass
    
    print(f"\n✅ Data saved to:")
    print(f"  Gaze CSV: {gaze_csv}")
    print(f"  Summary CSV: {summary_csv}")
    print(f"  Folder: {output_dir}")

if __name__ == "__main__":
    main()
