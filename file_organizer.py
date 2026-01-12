import os
import shutil
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk  # 탭과 프로그레스바를 위한 도구
import threading
import filecmp
from PIL import Image
import json

CONFIG_FILE = "settings.json"

# --- [공통] 설정 저장/불러오기 ---
def load_settings():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("input", ""), data.get("output", "")
        except Exception:
            pass
    return "", ""

def save_settings(input_path, output_path):
    data = {"input": input_path, "output": output_path}
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

# --- [공통] 로그 및 유틸 ---
def write_log(widget, message):
    widget.insert(tk.END, message + "\n")
    widget.see(tk.END)

def count_total_files(path):
    """진행률 계산을 위해 전체 파일 개수를 먼저 셉니다."""
    total = 0
    for root, dirs, files in os.walk(path):
        total += len(files)
    return total

# ==========================================
#  기능 1: Files by Year (파일 정리)
# ==========================================

def get_file_date(file_path):
    try:
        image = Image.open(file_path)
        exif_data = image._getexif()
        if exif_data:
            for tag_id in [36867, 306]: 
                if tag_id in exif_data:
                    date_str = exif_data[tag_id]
                    return datetime.datetime.strptime(date_str, "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    mtime = os.path.getmtime(file_path)
    return datetime.datetime.fromtimestamp(mtime)

def get_unique_destination(source, destination_folder, filename):
    base, extension = os.path.splitext(filename)
    dest_path = os.path.join(destination_folder, filename)

    if not os.path.exists(dest_path):
        return dest_path

    src_size = os.path.getsize(source)
    dest_size = os.path.getsize(dest_path)

    if src_size != dest_size:
        new_filename = f"{base}_nameDiff{extension}"
    else:
        is_identical = filecmp.cmp(source, dest_path, shallow=False)
        if is_identical:
            new_filename = f"{base}_similar{extension}"
        else:
            new_filename = f"{base}_sizeDiff{extension}"

    final_path = os.path.join(destination_folder, new_filename)
    counter = 1
    while os.path.exists(final_path):
        temp_name = f"{os.path.splitext(new_filename)[0]}_{counter}{extension}"
        final_path = os.path.join(destination_folder, temp_name)
        counter += 1
    return final_path

def remove_empty_folders(path, log_widget, folder_type="폴더"):
    deleted_count = 0
    for root, dirs, files in os.walk(path, topdown=False):
        for name in dirs:
            folder_path = os.path.join(root, name)
            try:
                os.rmdir(folder_path)
                deleted_count += 1
            except OSError:
                pass
    if deleted_count > 0:
        write_log(log_widget, f"[청소] {folder_type} 빈 폴더 {deleted_count}개 삭제 완료.")

def organize_logic(input_path, output_path, log_widget, status_label, progress_bar, btn_control):
    if not input_path or not output_path:
        messagebox.showerror("오류", "Input과 Output 경로를 모두 설정해주세요.")
        btn_control.config(state=tk.NORMAL)
        return

    try:
        write_log(log_widget, f"[-] 파일 스캔 중... (파일 개수 파악)")
        total_files = count_total_files(input_path)
        
        # 프로그레스바 초기화
        progress_bar['maximum'] = total_files
        progress_bar['value'] = 0
        
        write_log(log_widget, f"[-] 총 {total_files}개 파일 정리 시작: {input_path} -> {output_path}")
        
        count = 0
        processed_count = 0
        
        for root, dirs, files in os.walk(input_path):
            for filename in files:
                file_path = os.path.join(root, filename)
                try:
                    dt = get_file_date(file_path)
                    folder_structure = os.path.join(output_path, f"{dt.year}Y", f"{dt.year}_{dt.month:02d}", f"{dt.year}{dt.month:02d}{dt.day:02d}")
                    
                    if not os.path.exists(folder_structure):
                        os.makedirs(folder_structure)
                    
                    destination = get_unique_destination(file_path, folder_structure, filename)
                    shutil.move(file_path, destination)
                    count += 1
                    
                    moved_filename = os.path.basename(destination)
                    arrow = "->" if filename == moved_filename else "=> (이름변경)"
                    write_log(log_widget, f"[이동] {filename} {arrow} {moved_filename}")
                    status_label.config(text=f"작업 중: {filename}")
                    
                except Exception as e:
                    write_log(log_widget, f"[오류] {filename}: {str(e)}")
                
                # 진행률 업데이트
                processed_count += 1
                progress_bar['value'] = processed_count
        
        status_label.config(text="마무리 청소 중...")
        remove_empty_folders(input_path, log_widget, "Input")
        remove_empty_folders(output_path, log_widget, "Output")
        
        # 완료 시 바 꽉 채우기
        progress_bar['value'] = total_files
        status_label.config(text="작업 완료")
        messagebox.showinfo("완료", f"총 {count}개의 파일 정리 완료")

    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

# ==========================================
#  기능 2: Remove Duplicates (중복 삭제)
# ==========================================

def delete_similar_logic(target_path, log_widget, status_label, progress_bar, btn_control):
    if not target_path:
        messagebox.showerror("오류", "검사할 폴더를 선택해주세요.")
        btn_control.config(state=tk.NORMAL)
        return

    if not messagebox.askyesno("경고", "파일명에 '_similar'가 포함된 모든 파일을 영구 삭제합니다.\n계속 하시겠습니까?"):
        btn_control.config(state=tk.NORMAL)
        return

    try:
        write_log(log_widget, f"[-] 파일 스캔 중...")
        total_files = count_total_files(target_path)
        
        progress_bar['maximum'] = total_files
        progress_bar['value'] = 0

        write_log(log_widget, f"[-] 삭제 작업 시작: {target_path}")
        deleted_count = 0
        processed_count = 0
        
        for root, dirs, files in os.walk(target_path):
            for filename in files:
                processed_count += 1
                progress_bar['value'] = processed_count
                
                if "_similar" in filename:
                    file_path = os.path.join(root, filename)
                    try:
                        os.remove(file_path)
                        deleted_count += 1
                        write_log(log_widget, f"[삭제] {filename}")
                        status_label.config(text=f"삭제 중: {filename}")
                    except Exception as e:
                        write_log(log_widget, f"[삭제 실패] {filename}: {str(e)}")

        status_label.config(text="작업 완료")
        write_log(log_widget, f"[-] 총 {deleted_count}개의 중복(Similar) 파일을 삭제했습니다.")
        messagebox.showinfo("완료", f"총 {deleted_count}개의 파일을 삭제했습니다.")

    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

# ==========================================
#  UI 및 이벤트 핸들러
# ==========================================

def start_organize_thread():
    input_dir = entry_input.get()
    output_dir = entry_output.get()
    save_settings(input_dir, output_dir)
    btn_organize.config(state=tk.DISABLED)
    # [변경] progress_bar 인자 추가
    t = threading.Thread(target=organize_logic, args=(input_dir, output_dir, log_text, lbl_status, progress_bar, btn_organize))
    t.start()

def start_delete_similar_thread():
    target_dir = entry_manage_path.get()
    btn_delete_similar.config(state=tk.DISABLED)
    # [변경] progress_bar 인자 추가
    t = threading.Thread(target=delete_similar_logic, args=(target_dir, log_text, lbl_status, progress_bar, btn_delete_similar))
    t.start()

def select_folder(entry_widget):
    path = filedialog.askdirectory()
    if path:
        entry_widget.delete(0, tk.END)
        entry_widget.insert(0, path)

# --- 메인 윈도우 생성 ---
root = tk.Tk()
root.title("통합 파일 관리자 v4.0")
root.geometry("650x700") # 프로그레스바 공간만큼 높이 조금 증가

# 1. 탭 컨테이너
notebook = ttk.Notebook(root)
notebook.pack(padx=10, pady=10, fill="x")

# --- 탭 1: Files by Year ---
tab_organize = tk.Frame(notebook)
notebook.add(tab_organize, text="  Files by Year  ")

frame_org_input = tk.LabelFrame(tab_organize, text="경로 설정", padx=10, pady=10)
frame_org_input.pack(padx=10, pady=10, fill="x")

tk.Label(frame_org_input, text="원본 (Input):").grid(row=0, column=0, sticky="w")
entry_input = tk.Entry(frame_org_input, width=45)
entry_input.grid(row=0, column=1, padx=5)
tk.Button(frame_org_input, text="찾기", command=lambda: select_folder(entry_input)).grid(row=0, column=2)

tk.Label(frame_org_input, text="대상 (Output):").grid(row=1, column=0, sticky="w", pady=5)
entry_output = tk.Entry(frame_org_input, width=45)
entry_output.grid(row=1, column=1, padx=5)
tk.Button(frame_org_input, text="찾기", command=lambda: select_folder(entry_output)).grid(row=1, column=2)

btn_organize = tk.Button(tab_organize, text="파일 정리 시작 (Start)", bg="#e1f5fe", height=2, command=start_organize_thread)
btn_organize.pack(padx=10, pady=10, fill="x")

# --- 탭 2: Remove Duplicates ---
tab_manage = tk.Frame(notebook)
notebook.add(tab_manage, text="  Remove Duplicates  ")

frame_manage_input = tk.LabelFrame(tab_manage, text="관리 대상 폴더", padx=10, pady=10)
frame_manage_input.pack(padx=10, pady=10, fill="x")

entry_manage_path = tk.Entry(frame_manage_input, width=53)
entry_manage_path.pack(side="left", padx=5)
tk.Button(frame_manage_input, text="찾기", command=lambda: select_folder(entry_manage_path)).pack(side="left")

frame_actions = tk.LabelFrame(tab_manage, text="기능 선택", padx=10, pady=10)
frame_actions.pack(padx=10, pady=10, fill="x")

lbl_warn = tk.Label(frame_actions, text="※ 주의: 삭제된 파일은 복구할 수 없습니다.", fg="red")
lbl_warn.pack(anchor="w", pady=(0, 5))

btn_delete_similar = tk.Button(frame_actions, text="'_similar' 파일 일괄 삭제", bg="#ffebee", command=start_delete_similar_thread)
btn_delete_similar.pack(fill="x", pady=2)

# --- 공통 영역 (상태, 프로그레스바, 로그) ---
frame_common = tk.Frame(root, padx=10, pady=5)
frame_common.pack(fill="both", expand=True)

lbl_status = tk.Label(frame_common, text="대기 중...", fg="blue", anchor="w")
lbl_status.pack(fill="x")

# [추가됨] 프로그레스바
progress_bar = ttk.Progressbar(frame_common, orient="horizontal", mode="determinate")
progress_bar.pack(fill="x", pady=(0, 5))

log_text = scrolledtext.ScrolledText(frame_common, height=12)
log_text.pack(fill="both", expand=True)

# 설정 로드
saved_input, saved_output = load_settings()
if saved_input: entry_input.insert(0, saved_input)
if saved_output: 
    entry_output.insert(0, saved_output)
    entry_manage_path.insert(0, saved_output)

root.mainloop()