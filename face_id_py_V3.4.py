import sys
import warnings
warnings.filterwarnings("ignore")

# Monkey patch for pkgutil compatibility
import pkgutil
if not hasattr(pkgutil, 'ImpImporter'):
    class ImpImporter:
        pass
    pkgutil.ImpImporter = ImpImporter

from flask import Flask, Response
import face_recognition
import locale
import cv2
import face_recognition_models
import face_recognition
import os
import numpy as np
import tkinter as tk
from tkinter import simpledialog, messagebox, scrolledtext
from PIL import Image, ImageTk
import time
import serial
import serial.tools.list_ports
import json
from datetime import datetime

locale.setlocale(locale.LC_ALL, 'ru_RU.UTF-8')

# Функции для работы с COM-портом
def list_available_ports():
    """Получить список доступных COM-портов"""
    ports = serial.tools.list_ports.comports()
    available_ports = []
    
    print("\nДоступные COM-порты:")
    for i, port in enumerate(ports, 1):
        print(f"{i}. {port.device} - {port.description}")
        available_ports.append(port.device)
    
    return available_ports

def select_com_port():
    """Выбрать COM-порт вручную или пропустить"""
    available_ports = list_available_ports()
    
    if not available_ports:
        print("\nCOM-порты не найдены.")
        choice = input("Продолжить без COM-порта? (y/n): ").lower()
        if choice == 'y':
            return None
        else:
            print("Выход из программы.")
            exit()
    
    print("\nВарианты:")
    print("0. Пропустить и продолжить без COM-порта")
    
    while True:
        try:
            choice = input(f"\nВыберите COM-порт (0-{len(available_ports)}): ")
            
            if choice == '0':
                print("Продолжаем без COM-порта...")
                return None
            
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(available_ports):
                selected_port = available_ports[choice_idx]
                print(f"Выбран порт: {selected_port}")
                return selected_port
            else:
                print("Неверный выбор. Попробуйте снова.")
                
        except ValueError:
            print("Введите число.")
        except KeyboardInterrupt:
            print("\nПрервано пользователем.")
            return None

def initialize_serial_port(port_name=None, baudrate=115200, timeout=2):
    """Инициализировать последовательный порт"""
    if port_name is None:
        print("COM-порт не выбран. Работаем в режиме без устройства.")
        return None
    
    try:
        serial_port = serial.Serial(
            port=port_name,
            baudrate=baudrate,
            bytesize=8,
            timeout=timeout,
            stopbits=serial.STOPBITS_ONE
        )
        
        if serial_port.is_open:
            print(f"Успешно подключено к {port_name}")
            return serial_port
            
    except serial.SerialException as e:
        print(f"Ошибка подключения к {port_name}: {e}")
        choice = input("Продолжить без COM-порта? (y/n): ").lower()
        if choice == 'y':
            return None
        else:
            print("Выход из программы.")
            exit()
    
    return None

# Инициализация COM-порта
serialPort = initialize_serial_port(select_com_port())

DATA_DIR = "embeddings"
IMAGES_DIR = "user_images"
STATS_DIR = "user_stats"
camera_active = False

# Создание необходимых директорий
for directory in [DATA_DIR, IMAGES_DIR, STATS_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)

# Глобальные переменные для окон информации
current_info_window = None
last_recognized_user = None

# Функция для отправки данных на COM-порт
def send_serial_data(data):
    """Отправка данных на COM-порт с обработкой ошибок"""
    if serialPort and serialPort.is_open:
        try:
            if data == 1:
                serialPort.write(b'1')  # Лицо распознано
                print("Отправлено: 1 (Лицо распознано)")
            else:
                serialPort.write(b'0')  # Лицо не распознано
                print("Отправлено: 0 (Лицо не распознано)")
        except serial.SerialException as e:
            print(f"Ошибка отправки данных: {e}")
    else:
        print("COM-порт не доступен. Данные не отправлены.")

# Функция для сохранения статистики пользователя
def save_user_stats(name, action):
    """Сохранение статистики использования"""
    stats_file = os.path.join(STATS_DIR, f"{name}_stats.json")
    
    stats = {
        "last_updated": datetime.now().isoformat(),
        "total_scans": 0,
        "last_scan": None,
        "embedding_count": 0,
        "creation_date": None
    }
    
    if os.path.exists(stats_file):
        with open(stats_file, 'r') as f:
            stats = json.load(f)
    
    if action == "scan":
        stats["total_scans"] = stats.get("total_scans", 0) + 1
        stats["last_scan"] = datetime.now().isoformat()
        if not stats.get("creation_date"):
            stats["creation_date"] = datetime.now().isoformat()
    
    # Обновляем количество эмбеддингов
    npy_path = os.path.join(DATA_DIR, f"{name}.npy")
    if os.path.exists(npy_path):
        encodings = np.load(npy_path)
        stats["embedding_count"] = len(encodings)
    
    with open(stats_file, 'w') as f:
        json.dump(stats, f, indent=2)

# Функция для сохранения изображения пользователя
def save_user_image(name, image):
    """Сохранение изображения пользователя"""
    image_path = os.path.join(IMAGES_DIR, f"{name}.jpg")
    cv2.imwrite(image_path, image)
    return image_path

# Функция показа информации о пользователе (автоматически при распознавании)
def show_user_info_auto(name, face_image=None):
    """Показ информации о пользователе автоматически при распознавании"""
    global current_info_window, last_recognized_user
    
    print(f"Попытка показать информацию для: {name}")
    
    # Если это тот же пользователь, не обновляем окно
    if name == last_recognized_user and current_info_window is not None:
        try:
            # Проверяем, существует ли окно
            if current_info_window.winfo_exists():
                print("Окно уже открыто для этого пользователя")
                return
        except:
            # Если окно было уничтожено, сбрасываем переменную
            current_info_window = None
    
    last_recognized_user = name
    
    # Закрываем предыдущее окно информации
    if current_info_window is not None:
        try:
            current_info_window.destroy()
        except:
            pass
        current_info_window = None
    
    # Создание окна информации
    try:
        current_info_window = tk.Toplevel()
        current_info_window.title(f"Распознан: {name}")
        current_info_window.geometry("500x400")
        current_info_window.configure(bg='white')
        
        # Принудительно поднимаем окно на передний план
        current_info_window.attributes('-topmost', True)
        current_info_window.after_idle(current_info_window.attributes, '-topmost', False)
        
        # Позиционируем окно справа от основного окна видео
        current_info_window.geometry("+800+100")
        
        print(f"Окно информации создано для: {name}")
        
    except Exception as e:
        print(f"Ошибка создания окна: {e}")
        return
    
    # Основной фрейм
    main_frame = tk.Frame(current_info_window, bg='white')
    main_frame.pack(fill='both', expand=True, padx=10, pady=10)
    
    # Заголовок
    status_label = tk.Label(main_frame, text="✓ ЛИЦО РАСПОЗНАНО", 
                           font=("Arial", 16, "bold"), fg="green", bg='white')
    status_label.pack(pady=(0, 10))
    
    # Верхняя часть - фото и основная информация
    top_frame = tk.Frame(main_frame, bg='white')
    top_frame.pack(fill='x', pady=(0, 10))
    
    # Отображение текущего фото с камеры или сохраненного
    if face_image is not None:
        try:
            # Используем текущий кадр с камеры
            rgb_image = cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_image)
            pil_image = pil_image.resize((120, 120), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(pil_image)
            
            image_label = tk.Label(top_frame, image=photo, bg='white')
            image_label.image = photo
            image_label.pack(side='left', padx=(0, 15))
        except Exception as e:
            print(f"Ошибка загрузки изображения: {e}")
    
    # Информация о пользователе
    info_frame = tk.Frame(top_frame, bg='white')
    info_frame.pack(side='left', fill='both', expand=True)
    
    # Основная информация
    name_label = tk.Label(info_frame, text=f"ФИО: {name}", 
                         font=("Arial", 14, "bold"), bg='white')
    name_label.pack(anchor='w', pady=(0, 8))
    
    # Загрузка статистики
    stats_file = os.path.join(STATS_DIR, f"{name}_stats.json")
    current_time = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    
    if os.path.exists(stats_file):
        try:
            with open(stats_file, 'r') as f:
                stats = json.load(f)
            
            creation_date = datetime.fromisoformat(stats.get("creation_date", datetime.now().isoformat()))
            
            info_text = f"""Время: {current_time}
Регистрация: {creation_date.strftime('%d.%m.%Y')}
Сканирований: {stats.get('total_scans', 1)}
Образцов: {stats.get('embedding_count', 1)}
Статус: ✓ Верифицирован"""
        except Exception as e:
            info_text = f"""Время: {current_time}
Статус: ✓ Верифицирован"""
    else:
        info_text = f"""Время: {current_time}
Статус: ✓ Верифицирован"""
    
    stats_label = tk.Label(info_frame, text=info_text, 
                          font=("Arial", 10), bg='white', justify='left')
    stats_label.pack(anchor='w')
    
    # Техническая информация
    tech_frame = tk.Frame(main_frame, bg='white')
    tech_frame.pack(fill='both', expand=True, pady=(10, 0))
    
    tech_label = tk.Label(tech_frame, text="Технические данные:", 
                         font=("Arial", 11, "bold"), bg='white')
    tech_label.pack(anchor='w')
    
    tech_text = scrolledtext.ScrolledText(tech_frame, width=50, height=8, 
                                         font=("Consolas", 8))
    tech_text.pack(fill='both', expand=True)
    
    npy_path = os.path.join(DATA_DIR, f"{name}.npy")
    if os.path.exists(npy_path):
        try:
            encodings = np.load(npy_path)
            mean_encoding = np.mean(encodings, axis=0)
            
            tech_info = f"""Размерность: {encodings.shape[1]} измерений
Образцов: {encodings.shape[0]}
Диапазон: [{np.min(encodings):.4f}, {np.max(encodings):.4f}]
Среднее: {np.mean(encodings):.6f}
Отклонение: {np.std(encodings):.6f}

Первые 5 значений:
"""
            # Добавляем первые 5 значений
            for i, val in enumerate(mean_encoding[:5]):
                tech_info += f"{i+1}: {val:.4f}\n"
                
            tech_text.insert('1.0', tech_info)
        except Exception as e:
            tech_text.insert('1.0', f"Ошибка загрузки данных: {e}")
    else:
        tech_text.insert('1.0', "Данные эмбеддинга недоступны")
    
    tech_text.config(state='disabled')
    
    # Обновляем окно
    current_info_window.update()

# Функция показа информации о нераспознанном пользователе
def show_unknown_user_info():
    """Показ информации о нераспознанном лице"""
    global current_info_window
    
    print("Показ информации о нераспознанном лице")
    
    # Закрываем предыдущее окно информации
    if current_info_window is not None:
        try:
            current_info_window.destroy()
        except:
            pass
        current_info_window = None
    
    # Создание окна информации
    try:
        current_info_window = tk.Toplevel()
        current_info_window.title("Лицо не распознано")
        current_info_window.geometry("400x250")
        current_info_window.configure(bg='white')
        
        # Принудительно поднимаем окно на передний план
        current_info_window.attributes('-topmost', True)
        current_info_window.after_idle(current_info_window.attributes, '-topmost', False)
        
        # Позиционируем окно справа от основного окна видео
        current_info_window.geometry("+800+100")
        
        print("Окно 'Не распознано' создано")
        
    except Exception as e:
        print(f"Ошибка создания окна: {e}")
        return
    
    main_frame = tk.Frame(current_info_window, bg='white')
    main_frame.pack(fill='both', expand=True, padx=20, pady=20)
    
    # Иконка предупреждения
    warning_label = tk.Label(main_frame, text="⚠", 
                           font=("Arial", 48), fg="orange", bg='white')
    warning_label.pack(pady=10)
    
    # Текст информации
    status_label = tk.Label(main_frame, text="ЛИЦО НЕ РАСПОЗНАНО", 
                           font=("Arial", 16, "bold"), fg="red", bg='white')
    status_label.pack(pady=5)
    
    info_label = tk.Label(main_frame, text="""Неизвестное лицо

Лицо отсутствует в базе данных.""", 
                         font=("Arial", 11), bg='white', justify='center')
    info_label.pack(pady=10)
    
    time_label = tk.Label(main_frame, 
                         text=f"Время: {datetime.now().strftime('%H:%M:%S')}",
                         font=("Arial", 10), bg='white')
    time_label.pack(pady=5)
    
    # Обновляем окно
    current_info_window.update()

# Функция для сохранения или обновления эмбеддингов
def save_embedding(name, new_encoding, image=None):
    npy_path = os.path.join(DATA_DIR, f"{name}.npy")
    txt_path = os.path.join(DATA_DIR, f"{name} text.txt")

    if os.path.exists(npy_path):
        existing_encodings = np.load(npy_path)
        updated_encodings = np.vstack([existing_encodings, new_encoding])
    else:
        updated_encodings = np.array([new_encoding])

    np.save(npy_path, updated_encodings)

    # Сохраняем изображение если предоставлено
    if image is not None:
        save_user_image(name, image)

    # Сохраняем статистику
    save_user_stats(name, "scan")

    # Дополнительный вывод в .txt
    with open(txt_path, "w") as f:
        for encoding in updated_encodings:
            f.write(",".join(map(str, encoding)) + "\n")

    update_user_list()

# Функция загрузки всех сохранённых лиц
def load_known_faces():
    known_encodings = []
    known_names = []

    for file in os.listdir(DATA_DIR):
        if file.endswith(".npy"):
            path = os.path.join(DATA_DIR, file)
            encodings = np.load(path)

            # Усредняем несколько эмбеддингов
            mean_encoding = np.mean(encodings, axis=0)
            known_encodings.append(mean_encoding)
            known_names.append(os.path.splitext(file)[0])

    return known_encodings, known_names

# Функция обновления списка пользователей
def update_user_list():
    users_list.delete(0, tk.END)
    for file in os.listdir(DATA_DIR):
        if file.endswith(".npy"):
            users_list.insert(tk.END, os.path.splitext(file)[0])

# Функция сканирования лица
def scan_face():
    video_capture = cv2.VideoCapture(0)
    if not video_capture.isOpened():
        messagebox.showerror("Ошибка", "Не удалось открыть камеру!")
        return

    while True:
        ret, frame = video_capture.read()
        if not ret:
            continue

        cv2.putText(frame, "Нажмите 'S' для сохранения", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("Сканирование лица", frame)

        if cv2.waitKey(1) & 0xFF == ord('s'):
            break

    video_capture.release()
    cv2.destroyAllWindows()

    # Определение эмбеддинга
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    face_encodings = face_recognition.face_encodings(rgb_frame)

    if not face_encodings:
        messagebox.showerror("Ошибка", "Лицо не найдено!")
        send_serial_data(0)
        return
    
    send_serial_data(1)

    # Ввод имени
    name = simpledialog.askstring("Сканирование", "Введите ФИО:")
    if not name:
        messagebox.showerror("Ошибка", "ФИО не может быть пустым")
        return

    # Сохранение или обновление эмбеддинга
    save_embedding(name, face_encodings[0], frame)
    messagebox.showinfo("Успех", f"Пользователь {name} добавлен!")

# Функция распознавания лиц
def recognize_faces():
    global current_info_window, last_recognized_user
    
    video_capture = cv2.VideoCapture(0)
    if not video_capture.isOpened():
        messagebox.showerror("Ошибка", "Не удалось открыть камеру!")
        return

    known_encodings, known_names = load_known_faces()

    if not known_encodings:
        messagebox.showerror("Ошибка", "Нет загруженных эмбеддингов!")
        video_capture.release()
        return

    known_encodings = np.array(known_encodings)
    if known_encodings.ndim == 1:
        known_encodings = known_encodings.reshape(1, -1)

    prev_frame_time = 0
    last_face_detected = False
    last_recognized_name = None

    print("Начало распознавания...")

    while True:
        ret, frame = video_capture.read()
        if not ret:
            continue

        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

        current_face_detected = len(face_locations) > 0
        current_recognized_name = None

        # Обрабатываем каждое найденное лицо
        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            name = "Unknown"
            
            if known_encodings.size > 0:
                face_encoding = np.array(face_encoding).reshape(1, -1)
                distances = face_recognition.face_distance(known_encodings, face_encoding)
                best_match_index = np.argmin(distances)

                if distances[best_match_index] < 0.6:  # Увеличим порог для тестирования
                    name = known_names[best_match_index]
                    current_recognized_name = name
                    
                    print(f"Распознан: {name}")
                    # Показываем информацию о распознанном пользователе
                    show_user_info_auto(name, frame)
                    
                else:
                    print("Неизвестное лицо")
                    # Показываем информацию о нераспознанном лице
                    show_unknown_user_info()
            else:
                print("Нет известных лиц в базе")
                show_unknown_user_info()

            # Рисуем рамку и текст
            color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
            cv2.rectangle(frame, (left * 2, top * 2), (right * 2, bottom * 2), color, 2)
            cv2.putText(frame, name, (left * 2, top * 2 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)

        # Если лицо исчезло, закрываем окно информации
        if not current_face_detected and last_face_detected:
            print("Лицо исчезло")
            if current_info_window is not None:
                try:
                    current_info_window.destroy()
                except:
                    pass
                current_info_window = None
            last_recognized_name = None

        # Отправка данных на COM-порт
        if current_face_detected != last_face_detected:
            if current_face_detected:
                send_serial_data(1)
            else:
                send_serial_data(0)
            last_face_detected = current_face_detected

        # FPS
        new_frame_time = time.time()
        fps = 1 / (new_frame_time - prev_frame_time) if prev_frame_time > 0 else 0
        prev_frame_time = new_frame_time

        cv2.putText(frame, f"FPS: {int(fps)}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        cv2.imshow("Распознавание лиц", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    video_capture.release()
    cv2.destroyAllWindows()
    send_serial_data(0)
    
    # Закрываем окно информации при выходе
    if current_info_window is not None:
        try:
            current_info_window.destroy()
        except:
            pass
        current_info_window = None

# Функция удаления пользователя
def delete_user():
    selected = users_list.curselection()
    if not selected:
        messagebox.showerror("Ошибка", "Выберите пользователя для удаления")
        return

    name = users_list.get(selected[0])
    
    # Удаление всех файлов пользователя
    files_to_delete = [
        os.path.join(DATA_DIR, f"{name}.npy"),
        os.path.join(DATA_DIR, f"{name} text.txt"),
        os.path.join(IMAGES_DIR, f"{name}.jpg"),
        os.path.join(STATS_DIR, f"{name}_stats.json")
    ]
    
    deleted_count = 0
    for file_path in files_to_delete:
        if os.path.exists(file_path):
            os.remove(file_path)
            deleted_count += 1

    messagebox.showinfo("Удалено", f"Пользователь {name} удалён\nУдалено файлов: {deleted_count}")
    update_user_list()

# Функция для безопасного закрытия приложения
def on_closing():
    global current_info_window
    if current_info_window is not None:
        try:
            current_info_window.destroy()
        except:
            pass
    if serialPort and serialPort.is_open:
        serialPort.close()
        print("COM-порт закрыт.")
    root.destroy()

def server():
    app = Flask(__name__)

    def generate_frames():
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            raise RuntimeError("Не удалось открыть камеру.")

        try:
            while True:
                success, frame = cap.read()
                if not success:
                    break
                else:
                    ret, buffer = cv2.imencode('.jpg', frame)
                    if not ret:
                        continue
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                        b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        finally:
            cap.release()

        
    @app.route('/')
    def index():
        return '''
        <html>
        <body>
            <img src="/video_feed" width="640">
        </body>
        </html>
        '''

    @app.route('/video_feed')
    def video_feed():
        return Response(generate_frames(),
                        mimetype='multipart/x-mixed-replace; boundary=frame')

    if __name__ == '__main__':
        app.run(host='0.0.0.0', port=5000, debug=True)


# Графический интерфейс
root = tk.Tk()
root.title("Система распознавания лиц")
root.geometry("400x600")
root.protocol("WM_DELETE_WINDOW", on_closing)

frame = tk.Frame(root)
frame.pack(pady=20)

label = tk.Label(frame, text="Система распознавания лиц", font=("Arial", 16, "bold"))
label.pack(pady=10)

scan_button = tk.Button(frame, text="Сканировать лицо", command=scan_face, 
                       font=("Arial", 12), bg="lightblue", width=20)
scan_button.pack(pady=5)

recognize_button = tk.Button(frame, text="Запуск сервера", command=recognize_faces, 
                            font=("Arial", 12), bg="lightgreen", width=20)
recognize_button.pack(pady=5)

Server_button = tk.Button(frame, text="Распознать лица", command=server, 
                            font=("Arial", 12), bg="lightgreen", width=20)

delete_button = tk.Button(frame, text="Удалить пользователя", command=delete_user, 
                         font=("Arial", 12), bg="lightcoral", width=20)
delete_button.pack(pady=5)


# Список сохранённых пользователей
list_frame = tk.Frame(root)
list_frame.pack(pady=10)

tk.Label(list_frame, text="Зарегистрированные пользователи:", 
        font=("Arial", 12)).pack()

users_list = tk.Listbox(list_frame, height=10, width=30, font=("Arial", 10))
users_list.pack(pady=5)
update_user_list()

# Статус COM-порта
status_frame = tk.Frame(root)
status_frame.pack(pady=10)

if serialPort and serialPort.is_open:
    status_text = f"COM-порт: {serialPort.port} подключен"
    status_color = "green"
else:
    status_text = "COM-порт: не подключен (демо-режим)"
    status_color = "red"

status_label = tk.Label(status_frame, text=status_text, 
                       font=("Arial", 10), fg=status_color)
status_label.pack()

root.mainloop()