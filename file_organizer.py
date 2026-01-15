import os
import shutil
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk
import threading
import filecmp
from PIL import Image
import json

# ==========================================
#  [버전 정보 관리]
#  기능 개선: v4.0 -> v4.1
# ==========================================
APP_VERSION = "v4.1"
BUILD_DATE = datetime.datetime.now().strftime("%Y-%m-%d %H:%M") # 실행 시점 날짜 표시
CONFIG_FILE = "settings.json"

# --- [설정 관리] ---
def load_settings():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return (
                    data.get("input", ""), 
                    data.get("output", ""), 
                    data.get("keyword", "")
                )
        except Exception:
            pass
    return "", "", ""

def save_settings(input_path, output_path, keyword):
    data = {
        "input": input_path,
        "output": output_path,
        "keyword": keyword
    }
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

# --- [유틸리티] ---
def write_log(widget, message):
    widget.insert(tk.END, message + "\n")
    widget.see(tk.END)

def count_total_files(path):
    total = 0
    for root, dirs, files in os.walk(path):
        total += len(files)
    return total

# ==========================================
#  기능 1: Files by Year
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
        progress_bar['maximum'] = total_files
        progress_bar['value'] = 0
        
        write_log(log_widget, f"[-] 총 {total_files}개 파일 정리 시작")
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
                processed_count += 1
                progress_bar['value'] = processed_count
        
        status_label.config(text="마무리 청소 중...")
        remove_empty_folders(input_path, log_widget, "Input")
        remove_empty_folders(output_path, log_widget, "Output")
        progress_bar['value'] = total_files
        status_label.config(text="작업 완료")
        messagebox.showinfo("완료", f"총 {count}개의 파일 정리 완료")

    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

# ==========================================
#  기능 2: Remove Duplicates
# ==========================================
def delete_keyword_logic(target_path, keyword, log_widget, status_label, progress_bar, btn_control):
    if not target_path:
        messagebox.showerror("오류", "검사할 폴더를 선택해주세요.")
        btn_control.config(state=tk.NORMAL)
        return
    if not keyword:
        messagebox.showerror("오류", "삭제할 단어를 입력해주세요.")
        btn_control.config(state=tk.NORMAL)
        return

    confirm_msg = f"파일명에 '{keyword}' 단어가 포함된\n모든 파일을 영구 삭제합니다.\n\n정말 삭제하시겠습니까?"
    if not messagebox.askyesno("삭제 확인", confirm_msg):
        btn_control.config(state=tk.NORMAL)
        return

    try:
        write_log(log_widget, f"[-] 파일 스캔 중...")
        total_files = count_total_files(target_path)
        progress_bar['maximum'] = total_files
        progress_bar['value'] = 0

        write_log(log_widget, f"[-] '{keyword}' 포함 파일 삭제 시작")
        deleted_count = 0
        processed_count = 0
        
        for root, dirs, files in os.walk(target_path):
            for filename in files:
                processed_count += 1
                progress_bar['value'] = processed_count
                if keyword in filename:
                    file_path = os.path.join(root, filename)
                    try:
                        os.remove(file_path)
                        deleted_count += 1
                        write_log(log_widget, f"[삭제] {filename}")
                        status_label.config(text=f"삭제 중: {filename}")
                    except Exception as e:
                        write_log(log_widget, f"[삭제 실패] {filename}: {str(e)}")

        status_label.config(text="작업 완료")
        write_log(log_widget, f"[-] 총 {deleted_count}개의 '{keyword}' 포함 파일을 삭제했습니다.")
        messagebox.showinfo("완료", f"총 {deleted_count}개의 파일을 삭제했습니다.")

    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

# ==========================================
#  UI 및 실행
# ==========================================
def start_organize_thread():
    input_dir = entry_input.get()
    output_dir = entry_output.get()
    keyword = entry_keyword.get().strip()
    save_settings(input_dir, output_dir, keyword)
    btn_organize.config(state=tk.DISABLED)
    t = threading.Thread(target=organize_logic, args=(input_dir, output_dir, log_text, lbl_status, progress_bar, btn_organize))
    t.start()

def start_delete_keyword_thread():
    target_dir = entry_manage_path.get()
    keyword = entry_keyword.get().strip()
    input_dir = entry_input.get()
    output_dir = entry_output.get()
    save_settings(input_dir, output_dir, keyword)
    btn_delete_keyword.config(state=tk.DISABLED)
    t = threading.Thread(target=delete_keyword_logic, args=(target_dir, keyword, log_text, lbl_status, progress_bar, btn_delete_keyword))
    t.start()

def select_folder(entry_widget):
    path = filedialog.askdirectory()
    if path:
        entry_widget.delete(0, tk.END)
        entry_widget.insert(0, path)

# --- 메인 윈도우 ---
root = tk.Tk()
# [중요] 윈도우 제목에 버전과 빌드 날짜 표시
root.title(f"통합 파일 관리자 {APP_VERSION} (Build: {BUILD_DATE})")
root.geometry("650x700")

notebook = ttk.Notebook(root)
notebook.pack(padx=10, pady=10, fill="x")

# Tab 1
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

# Tab 2
tab_manage = tk.Frame(notebook)
notebook.add(tab_manage, text="  Remove Duplicates  ")
frame_manage_input = tk.LabelFrame(tab_manage, text="관리 대상 폴더", padx=10, pady=10)
frame_manage_input.pack(padx=10, pady=10, fill="x")
entry_manage_path = tk.Entry(frame_manage_input, width=53)
entry_manage_path.pack(side="left", padx=5)
tk.Button(frame_manage_input, text="찾기", command=lambda: select_folder(entry_manage_path)).pack(side="left")

# [UI 변경 적용] 입력창과 버튼 분리
frame_actions = tk.LabelFrame(tab_manage, text="삭제 조건 설정", padx=10, pady=10)
frame_actions.pack(padx=10, pady=10, fill="x")

tk.Label(frame_actions, text="삭제할 단어 입력 (파일명에 포함시 삭제):").pack(anchor="w")
entry_keyword = tk.Entry(frame_actions, width=50)
entry_keyword.pack(fill="x", pady=(5, 10))

btn_delete_keyword = tk.Button(frame_actions, text="파일 일괄 삭제", bg="#ffebee", height=2, command=start_delete_keyword_thread)
btn_delete_keyword.pack(fill="x", pady=5)

lbl_warn = tk.Label(frame_actions, text="※ 주의: 복구할 수 없으니 신중하게 실행하세요.", fg="red")
lbl_warn.pack(anchor="w")

# 공통 영역
frame_common = tk.Frame(root, padx=10, pady=5)
frame_common.pack(fill="both", expand=True)
lbl_status = tk.Label(frame_common, text="대기 중...", fg="blue", anchor="w")
lbl_status.pack(fill="x")
progress_bar = ttk.Progressbar(frame_common, orient="horizontal", mode="determinate")
progress_bar.pack(fill="x", pady=(0, 5))
log_text = scrolledtext.ScrolledText(frame_common, height=12)
log_text.pack(fill="both", expand=True)

# 설정 로드
saved_input, saved_output, saved_keyword = load_settings()
if saved_input: entry_input.insert(0, saved_input)
if saved_output: 
    entry_output.insert(0, saved_output)
    entry_manage_path.insert(0, saved_output)
if saved_keyword:
    entry_keyword.delete(0, tk.END)
    entry_keyword.insert(0, saved_keyword)

root.mainloop()