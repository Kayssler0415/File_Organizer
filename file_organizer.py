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
#  [버전 정보]
#  UI 개선 (각 탭별 독립 로그/프로그레스바 적용): v5.3 -> v5.4
# ==========================================
APP_VERSION = "v5.4"
BUILD_DATE = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
CONFIG_FILE = "settings.json"

# --- [설정 관리] ---
def load_settings():
    default_settings = {
        "input_path": "", "output_path": "",
        "manage_path": "", "keyword": "",
        "src_path": "", "dst_path": ""
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_settings.update(data)
        except Exception:
            pass
    return default_settings

def save_settings(new_data):
    current_settings = load_settings()
    current_settings.update(new_data)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(current_settings, f, indent=4)
    except Exception:
        pass

# --- [유틸리티] ---
def write_log(widget, message):
    """지정된 위젯에 로그를 출력합니다."""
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
        write_log(log_widget, f"[-] 파일 스캔 중...")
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
    if not target_path or not keyword:
        messagebox.showerror("오류", "경로와 키워드를 확인해주세요.")
        btn_control.config(state=tk.NORMAL)
        return
    if not messagebox.askyesno("삭제 확인", f"'{keyword}' 포함 파일을 정말 삭제하시겠습니까?"):
        btn_control.config(state=tk.NORMAL)
        return
    try:
        write_log(log_widget, f"[-] 파일 스캔 중...")
        total_files = count_total_files(target_path)
        progress_bar['maximum'] = total_files
        progress_bar['value'] = 0
        write_log(log_widget, f"[-] 삭제 시작")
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
        write_log(log_widget, f"[-] 총 {deleted_count}개 삭제 완료")
        messagebox.showinfo("완료", f"총 {deleted_count}개 삭제 완료")
    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

# ==========================================
#  기능 3: Folder Compare
# ==========================================
def get_folder_files_info(folder_path):
    file_info = {} 
    for root, dirs, files in os.walk(folder_path):
        for filename in files:
            full_path = os.path.join(root, filename)
            rel_path = os.path.relpath(full_path, folder_path)
            try:
                stats = os.stat(full_path)
                file_info[rel_path] = (stats.st_size, int(stats.st_mtime))
            except OSError:
                pass
    return file_info

def compare_folders_logic(src_path, dst_path, tree_widget, status_label, progress_bar, btn_control):
    if not src_path or not dst_path:
        messagebox.showerror("오류", "Source와 Destination 폴더를 모두 선택해주세요.")
        btn_control.config(state=tk.NORMAL)
        return

    try:
        for item in tree_widget.get_children():
            tree_widget.delete(item)

        status_label.config(text="파일 목록 스캔 중...")
        src_files = get_folder_files_info(src_path)
        dst_files = get_folder_files_info(dst_path)

        all_keys = set(src_files.keys()) | set(dst_files.keys())
        total_items = len(all_keys)
        progress_bar['maximum'] = total_items
        progress_bar['value'] = 0
        
        diff_count = 0
        
        for idx, rel_path in enumerate(sorted(all_keys)):
            status_label.config(text=f"비교 중: {rel_path}")
            display_path = os.sep + rel_path

            if rel_path in src_files and rel_path not in dst_files:
                tree_widget.insert("", "end", values=("[ + ]", "->", display_path), tags=("added",))
                diff_count += 1
            elif rel_path not in src_files and rel_path in dst_files:
                tree_widget.insert("", "end", values=("[ - ]", "<-", display_path), tags=("removed",))
                diff_count += 1
            else:
                src_size, src_mtime = src_files[rel_path]
                dst_size, dst_mtime = dst_files[rel_path]
                if src_size != dst_size or src_mtime != dst_mtime:
                    tree_widget.insert("", "end", values=("[ != ]", "X", display_path), tags=("modified",))
                    diff_count += 1
            
            progress_bar['value'] = idx + 1
            if idx % 100 == 0:
                progress_bar.update()

        status_label.config(text=f"비교 완료. 차이점 {diff_count}개 발견.")
        if diff_count == 0:
            messagebox.showinfo("결과", "두 폴더가 완벽하게 동일합니다!")
        else:
            messagebox.showinfo("결과", f"총 {diff_count}개의 차이점이 발견되었습니다.")

    except Exception as e:
        messagebox.showerror("오류", str(e))
    finally:
        btn_control.config(state=tk.NORMAL)

def on_tree_double_click(event):
    item_id = tree_result.identify_row(event.y)
    if not item_id:
        return
    values = tree_result.item(item_id, 'values')
    if not values:
        return
    status, action, display_path = values
    rel_path = display_path.lstrip(os.sep)
    src_root = entry_src.get()
    dst_root = entry_dst.get()

    try:
        # [Tab 3 전용 로그] Tab 3의 로그 위젯을 사용해야 함
        target_log_widget = log_text_tab3 

        if action == "->": 
            source_file = os.path.join(src_root, rel_path)
            target_file = os.path.join(dst_root, rel_path)
            os.makedirs(os.path.dirname(target_file), exist_ok=True)
            shutil.copy2(source_file, target_file)
            write_log(target_log_widget, f"[동기화 성공] {display_path} (Source -> Dest)")
            tree_result.delete(item_id)

        elif action == "<-": 
            source_file = os.path.join(dst_root, rel_path)
            target_file = os.path.join(src_root, rel_path)
            os.makedirs(os.path.dirname(target_file), exist_ok=True)
            shutil.copy2(source_file, target_file)
            write_log(target_log_widget, f"[동기화 성공] {display_path} (Dest -> Source)")
            tree_result.delete(item_id)

        elif action == "X":
            messagebox.showinfo("알림", "수정된 파일은 직접 확인이 필요합니다.")

    except Exception as e:
        messagebox.showerror("동기화 실패", f"파일 복사 중 오류 발생:\n{str(e)}")


# ==========================================
#  UI 및 스레드 실행
# ==========================================
def start_organize_thread():
    input_dir = entry_input.get()
    output_dir = entry_output.get()
    save_settings({"input_path": input_dir, "output_path": output_dir})
    btn_organize.config(state=tk.DISABLED)
    # [변경] Tab 1 전용 위젯 전달
    t = threading.Thread(target=organize_logic, args=(input_dir, output_dir, log_text_tab1, lbl_status_tab1, progress_bar_tab1, btn_organize))
    t.start()

def start_delete_keyword_thread():
    target_dir = entry_manage_path.get()
    keyword = entry_keyword.get().strip()
    save_settings({"manage_path": target_dir, "keyword": keyword})
    btn_delete_keyword.config(state=tk.DISABLED)
    # [변경] Tab 2 전용 위젯 전달
    t = threading.Thread(target=delete_keyword_logic, args=(target_dir, keyword, log_text_tab2, lbl_status_tab2, progress_bar_tab2, btn_delete_keyword))
    t.start()

def start_compare_thread():
    src = entry_src.get()
    dst = entry_dst.get()
    save_settings({"src_path": src, "dst_path": dst})
    btn_compare.config(state=tk.DISABLED)
    # [변경] Tab 3 전용 위젯 전달
    t = threading.Thread(target=compare_folders_logic, args=(src, dst, tree_result, lbl_status_tab3, progress_bar_tab3, btn_compare))
    t.start()

def select_folder(entry_widget):
    path = filedialog.askdirectory()
    if path:
        entry_widget.delete(0, tk.END)
        entry_widget.insert(0, path)

# --- 메인 윈도우 ---
root = tk.Tk()
root.title(f"통합 파일 관리자 {APP_VERSION} (Build: {BUILD_DATE})")
root.geometry("750x850") # 높이를 조금 더 확보

style = ttk.Style()
style.configure("Treeview", rowheight=25)

notebook = ttk.Notebook(root)
notebook.pack(padx=10, pady=10, fill="both", expand=True)

# -----------------------------------------------------------
# Tab 1: Files by Year (구조 변경: 빈 공간 없이 로그 채우기)
# -----------------------------------------------------------
tab_organize = tk.Frame(notebook)
notebook.add(tab_organize, text="  Files by Year  ")

frame_org_input = tk.LabelFrame(tab_organize, text="경로 설정", padx=10, pady=10)
frame_org_input.pack(padx=10, pady=10, fill="x")

tk.Label(frame_org_input, text="원본 (Input):").grid(row=0, column=0, sticky="w")
entry_input = tk.Entry(frame_org_input, width=50)
entry_input.grid(row=0, column=1, padx=5)
tk.Button(frame_org_input, text="찾기", command=lambda: select_folder(entry_input)).grid(row=0, column=2)

tk.Label(frame_org_input, text="대상 (Output):").grid(row=1, column=0, sticky="w", pady=5)
entry_output = tk.Entry(frame_org_input, width=50)
entry_output.grid(row=1, column=1, padx=5)
tk.Button(frame_org_input, text="찾기", command=lambda: select_folder(entry_output)).grid(row=1, column=2)

btn_organize = tk.Button(tab_organize, text="파일 정리 시작 (Start)", bg="#e1f5fe", height=2, command=start_organize_thread)
btn_organize.pack(padx=10, pady=10, fill="x")

# [Tab 1 전용] 상태, 프로그레스바, 로그
frame_log_tab1 = tk.Frame(tab_organize, padx=10, pady=5)
frame_log_tab1.pack(fill="both", expand=True) # expand=True로 남은 공간 채움

lbl_status_tab1 = tk.Label(frame_log_tab1, text="대기 중...", fg="blue", anchor="w")
lbl_status_tab1.pack(fill="x")
progress_bar_tab1 = ttk.Progressbar(frame_log_tab1, orient="horizontal", mode="determinate")
progress_bar_tab1.pack(fill="x", pady=(0, 5))
log_text_tab1 = scrolledtext.ScrolledText(frame_log_tab1) # 높이 지정 안함 -> 자동 채움
log_text_tab1.pack(fill="both", expand=True)

# -----------------------------------------------------------
# Tab 2: Remove Duplicates (구조 변경: 빈 공간 없이 로그 채우기)
# -----------------------------------------------------------
tab_manage = tk.Frame(notebook)
notebook.add(tab_manage, text="  Remove Duplicates  ")

frame_manage_input = tk.LabelFrame(tab_manage, text="관리 대상 폴더", padx=10, pady=10)
frame_manage_input.pack(padx=10, pady=10, fill="x")
entry_manage_path = tk.Entry(frame_manage_input, width=58)
entry_manage_path.pack(side="left", padx=5)
tk.Button(frame_manage_input, text="찾기", command=lambda: select_folder(entry_manage_path)).pack(side="left")

frame_actions = tk.LabelFrame(tab_manage, text="삭제 조건 설정", padx=10, pady=10)
frame_actions.pack(padx=10, pady=10, fill="x")
tk.Label(frame_actions, text="삭제할 단어 입력 (파일명에 포함시 삭제):").pack(anchor="w")
entry_keyword = tk.Entry(frame_actions, width=50)
entry_keyword.pack(fill="x", pady=(5, 10))
btn_delete_keyword = tk.Button(frame_actions, text="파일 일괄 삭제", bg="#ffebee", height=2, command=start_delete_keyword_thread)
btn_delete_keyword.pack(fill="x", pady=5)
tk.Label(frame_actions, text="※ 주의: 복구할 수 없으니 신중하게 실행하세요.", fg="red").pack(anchor="w")

# [Tab 2 전용] 상태, 프로그레스바, 로그
frame_log_tab2 = tk.Frame(tab_manage, padx=10, pady=5)
frame_log_tab2.pack(fill="both", expand=True) # expand=True로 남은 공간 채움

lbl_status_tab2 = tk.Label(frame_log_tab2, text="대기 중...", fg="blue", anchor="w")
lbl_status_tab2.pack(fill="x")
progress_bar_tab2 = ttk.Progressbar(frame_log_tab2, orient="horizontal", mode="determinate")
progress_bar_tab2.pack(fill="x", pady=(0, 5))
log_text_tab2 = scrolledtext.ScrolledText(frame_log_tab2)
log_text_tab2.pack(fill="both", expand=True)

# -----------------------------------------------------------
# Tab 3: Folder Compare (기존 구조 유지 + 하단 로그창)
# -----------------------------------------------------------
tab_compare = tk.Frame(notebook)
notebook.add(tab_compare, text="  Folder Compare  ")

frame_cmp_input = tk.LabelFrame(tab_compare, text="비교 대상 폴더", padx=10, pady=10)
frame_cmp_input.pack(padx=10, pady=10, fill="x")
tk.Label(frame_cmp_input, text="기준 폴더 (Source):").grid(row=0, column=0, sticky="w")
entry_src = tk.Entry(frame_cmp_input, width=50)
entry_src.grid(row=0, column=1, padx=5)
tk.Button(frame_cmp_input, text="찾기", command=lambda: select_folder(entry_src)).grid(row=0, column=2)
tk.Label(frame_cmp_input, text="비교 폴더 (Dest):").grid(row=1, column=0, sticky="w", pady=5)
entry_dst = tk.Entry(frame_cmp_input, width=50)
entry_dst.grid(row=1, column=1, padx=5)
tk.Button(frame_cmp_input, text="찾기", command=lambda: select_folder(entry_dst)).grid(row=1, column=2)
btn_compare = tk.Button(tab_compare, text="폴더 비교 시작 (Compare)", bg="#e8f5e9", height=2, command=start_compare_thread)
btn_compare.pack(padx=10, pady=5, fill="x")

# 리스트 영역 (여기는 expand=True로 중간을 채움)
frame_tree = tk.Frame(tab_compare)
frame_tree.pack(fill="both", expand=True, padx=10, pady=5)
scrollbar = ttk.Scrollbar(frame_tree)
scrollbar.pack(side="right", fill="y")
tree_result = ttk.Treeview(frame_tree, columns=("status", "action", "path"), show="headings", yscrollcommand=scrollbar.set)
tree_result.heading("status", text="상태")
tree_result.heading("action", text="동기화")
tree_result.heading("path", text="파일 경로 (Relative Path)")
tree_result.column("status", width=60, anchor="center")
tree_result.column("action", width=60, anchor="center")
tree_result.column("path", width=550)
tree_result.tag_configure("added", foreground="green")
tree_result.tag_configure("removed", foreground="red")
tree_result.tag_configure("modified", foreground="#FF8C00")
tree_result.bind("<Double-1>", on_tree_double_click)
tree_result.pack(fill="both", expand=True)
scrollbar.config(command=tree_result.yview)
tk.Label(tab_compare, text="ⓘ 목록을 더블 클릭하면 화살표 방향대로 파일을 복사(동기화)합니다.", fg="gray").pack(pady=5)

# [Tab 3 전용] 하단 로그 영역 (높이 고정)
frame_log_tab3 = tk.Frame(tab_compare, padx=10, pady=5)
frame_log_tab3.pack(fill="x", side="bottom")

log_text_tab3 = scrolledtext.ScrolledText(frame_log_tab3, height=12) # 높이 12줄 고정
log_text_tab3.pack(fill="x", side="bottom")
progress_bar_tab3 = ttk.Progressbar(frame_log_tab3, orient="horizontal", mode="determinate")
progress_bar_tab3.pack(fill="x", side="bottom", pady=(0, 5))
lbl_status_tab3 = tk.Label(frame_log_tab3, text="대기 중...", fg="blue", anchor="w")
lbl_status_tab3.pack(fill="x", side="bottom")

# -----------------------------------------------------------
# 설정 로드 및 실행
# -----------------------------------------------------------
settings = load_settings()
entry_input.insert(0, settings.get("input_path", ""))
entry_output.insert(0, settings.get("output_path", ""))
entry_manage_path.insert(0, settings.get("manage_path", ""))
entry_keyword.insert(0, settings.get("keyword", ""))
entry_src.insert(0, settings.get("src_path", ""))
entry_dst.insert(0, settings.get("dst_path", ""))

root.mainloop()