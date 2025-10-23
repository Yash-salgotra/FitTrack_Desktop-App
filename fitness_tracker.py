import tkinter
from tkinter import ttk, messagebox, filedialog
import customtkinter
import sqlite3
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from PIL import Image, ImageTk
from io import BytesIO
import csv
import shutil
import os
import threading
from queue import Queue

if not os.path.exists('images'):
    os.makedirs('images')

def init_db():
    conn = sqlite3.connect('fitness_data.db')
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            workout_type TEXT NOT NULL,
            duration INTEGER NOT NULL,
            calories INTEGER,
            notes TEXT,
            sets INTEGER,
            reps INTEGER,
            weight REAL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            goal_type TEXT NOT NULL,
            target_value REAL NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS body_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            weight REAL,
            body_fat_percentage REAL,
            notes TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS workout_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            template_name TEXT NOT NULL,
            workout_type TEXT NOT NULL,
            duration INTEGER,
            calories INTEGER,
            notes TEXT,
            sets INTEGER,
            reps INTEGER,
            weight REAL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    conn.commit()
    conn.close()

class FitnessTrackerApp(customtkinter.CTk):
    def __init__(self):
        super().__init__()

        self.user_id = None
        self.username = None

        self.title("Fitness Tracker & Analyzer")
        self.geometry("1200x700")
        self.min_width = 1000
        self.min_height = 600
        self.minsize(self.min_width, self.min_height)

        customtkinter.set_appearance_mode("dark")
        customtkinter.set_default_color_theme("green")

        self.current_theme = "Dark"
        self._resize_job = None

        self.ui_queue = Queue()
        self.check_queue()

        self.background_image_path = "images/gym_bg.jpg"
        self.load_background_image()

        self.login_frame = customtkinter.CTkFrame(self, fg_color="transparent")
        self.login_frame.place(relx=0.5, rely=0.5, anchor=tkinter.CENTER)
        self.setup_login_ui()
        
        self.main_app_frame = customtkinter.CTkFrame(self, fg_color="transparent")

        self.fig = None
        self.ax = None
        self.canvas = None
        self.metrics_fig = None
        self.metrics_ax = None
        self.metrics_canvas = None


    def check_queue(self):
        try:
            message = self.ui_queue.get(0)
            if callable(message):
                message()
        except Exception:
            pass
        self.after(100, self.check_queue)


    def load_background_image(self):
        self.bg_label = tkinter.Label(self)
        self.bg_label.place(relwidth=1, relheight=1)

        def _task():
            try:
                if os.path.exists(self.background_image_path):
                    img_data = Image.open(self.background_image_path)
                    self.bg_image_raw = img_data
                else:
                    raise FileNotFoundError(f"{self.background_image_path} not found")
                
            except Exception as e:
                print(f"Error loading background image: {e}")
                self.ui_queue.put(lambda: messagebox.showwarning("Background Image Error", 
                                f"Could not load '{self.background_image_path}'. Using solid color."))
                self.ui_queue.put(lambda: self.bg_label.destroy())
                self.ui_queue.put(lambda: self.configure(bg="gray17"))

        threading.Thread(target=_task, daemon=True).start()
        self.bind("<Configure>", self.on_resize)


    def resize_background_image(self, event=None):
        if hasattr(self, 'bg_image_raw') and self.bg_image_raw:
            current_width = self.winfo_width()
            current_height = self.winfo_height()
            if current_width == 1 or current_height == 1:
                current_width = self.min_width
                current_height = self.min_height

            img_width, img_height = self.bg_image_raw.size
            
            aspect_ratio_window = current_width / current_height
            aspect_ratio_img = img_width / img_height

            if aspect_ratio_img > aspect_ratio_window:
                new_height = current_height
                new_width = int(new_height * aspect_ratio_img)
            else:
                new_width = current_width
                new_height = int(new_width / aspect_ratio_img)

            resized_image = self.bg_image_raw.resize((new_width, new_height), Image.LANCZOS)
            self.bg_image_tk = ImageTk.PhotoImage(resized_image)
            if hasattr(self, 'bg_label') and self.bg_label.winfo_exists():
                self.bg_label.configure(image=self.bg_image_tk)
                self.bg_label.image = self.bg_image_tk

    def on_resize(self, event):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(250, lambda: self.resize_background_image(event))

    def setup_login_ui(self):
        self.login_frame.grid_columnconfigure(0, weight=1)
        self.login_frame.grid_rowconfigure((0,1,2,3,4,5), weight=1)

        login_title = customtkinter.CTkLabel(self.login_frame, text="Welcome to FitTrack+", font=customtkinter.CTkFont(size=28, weight="bold"))
        login_title.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.username_entry = customtkinter.CTkEntry(self.login_frame, placeholder_text="Username", width=250)
        self.username_entry.grid(row=1, column=0, padx=20, pady=10)

        self.password_entry = customtkinter.CTkEntry(self.login_frame, placeholder_text="Password", show="*", width=250)
        self.password_entry.grid(row=2, column=0, padx=20, pady=10)

        login_button = customtkinter.CTkButton(self.login_frame, text="Login", command=self.attempt_login, width=250)
        login_button.grid(row=3, column=0, padx=20, pady=10)

        signup_button = customtkinter.CTkButton(self.login_frame, text="Sign Up", command=self.attempt_signup, width=250)
        signup_button.grid(row=4, column=0, padx=20, pady=10)

        self.login_message_label = customtkinter.CTkLabel(self.login_frame, text="", text_color="red")
        self.login_message_label.grid(row=5, column=0, padx=20, pady=5)


    def attempt_login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        
        if not username or not password:
             self.login_message_label.configure(text="Please enter username and password.")
             return

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username = ? AND password = ?", (username, password))
        result = cursor.fetchone()
        conn.close()

        if result:
            self.user_id = result[0]
            self.username = username
            self.login_frame.destroy()
            self.setup_main_app_ui()
        else:
            self.login_message_label.configure(text="Invalid username or password.")
            self.password_entry.delete(0, tkinter.END)

    def attempt_signup(self):
        username = self.username_entry.get()
        password = self.password_entry.get()

        if not username or not password:
            self.login_message_label.configure(text="Username and password cannot be empty.")
            return

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            self.user_id = cursor.lastrowid
            self.username = username
            conn.close()
            messagebox.showinfo("Success", "Account created successfully! Logging in...")
            self.login_frame.destroy()
            self.setup_main_app_ui()
        except sqlite3.IntegrityError:
            self.login_message_label.configure(text="Username already exists. Please choose another.")
            self.username_entry.delete(0, tkinter.END)
            self.password_entry.delete(0, tkinter.END)
        except Exception as e:
            self.login_message_label.configure(text=f"An error occurred: {e}")
        finally:
            if conn:
                conn.close()

    def setup_main_app_ui(self):
        self.main_app_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.main_app_frame.grid_columnconfigure(1, weight=1)
        self.main_app_frame.grid_rowconfigure(0, weight=1)
        
        self.sidebar_frame = customtkinter.CTkFrame(self.main_app_frame, width=180, corner_radius=0, fg_color=("gray92", "gray14"))
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew") 
        self.sidebar_frame.grid_rowconfigure(6, weight=1)

        self.logo_label = customtkinter.CTkLabel(self.sidebar_frame, text=f"FitTrack+\n({self.username})", font=customtkinter.CTkFont(size=22, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.sidebar_buttons = [] 
        
        self.add_workout_button = customtkinter.CTkButton(self.sidebar_frame, text="➕ Add Workout", command=self.show_add_workout_frame, fg_color="transparent")
        self.add_workout_button.grid(row=1, column=0, padx=20, pady=12)
        self.sidebar_buttons.append(self.add_workout_button)

        self.view_workouts_button = customtkinter.CTkButton(self.sidebar_frame, text="📋 View Workouts", command=self.show_view_workouts_frame, fg_color="transparent")
        self.view_workouts_button.grid(row=2, column=0, padx=20, pady=12)
        self.sidebar_buttons.append(self.view_workouts_button)

        self.analyzer_button = customtkinter.CTkButton(self.sidebar_frame, text="📈 Analyzer", command=self.show_analyzer_frame, fg_color="transparent")
        self.analyzer_button.grid(row=3, column=0, padx=20, pady=12)
        self.sidebar_buttons.append(self.analyzer_button)
        
        self.goals_button = customtkinter.CTkButton(self.sidebar_frame, text="🎯 Goals", command=self.show_goals_frame, fg_color="transparent")
        self.goals_button.grid(row=4, column=0, padx=20, pady=12)
        self.sidebar_buttons.append(self.goals_button)
        
        self.metrics_button = customtkinter.CTkButton(self.sidebar_frame, text="📊 Body Metrics", command=self.show_metrics_frame, fg_color="transparent")
        self.metrics_button.grid(row=5, column=0, padx=20, pady=12)
        self.sidebar_buttons.append(self.metrics_button)

        self.appearance_mode_label = customtkinter.CTkLabel(self.sidebar_frame, text="Theme:", anchor="w")
        self.appearance_mode_label.grid(row=7, column=0, padx=20, pady=(10, 0))
        self.appearance_mode_optionemenu = customtkinter.CTkOptionMenu(self.sidebar_frame, values=["Dark", "Light", "System"],
                                                                         command=self.change_appearance_mode_event)
        self.appearance_mode_optionemenu.grid(row=8, column=0, padx=20, pady=(10, 20))
        self.appearance_mode_optionemenu.set("Dark")

        self.export_button = customtkinter.CTkButton(self.sidebar_frame, text="⬇ Export Data", command=self.export_data)
        self.export_button.grid(row=9, column=0, padx=20, pady=5)
        
        self.backup_button = customtkinter.CTkButton(self.sidebar_frame, text="💾 Backup DB", command=self.backup_database)
        self.backup_button.grid(row=10, column=0, padx=20, pady=5)

        self.restore_button = customtkinter.CTkButton(self.sidebar_frame, text="↩ Restore DB", command=self.restore_database)
        self.restore_button.grid(row=11, column=0, padx=20, pady=5)

        self.logout_button = customtkinter.CTkButton(self.sidebar_frame, text="🚪 Logout", command=self.logout, fg_color="red", hover_color="#C00000")
        self.logout_button.grid(row=12, column=0, padx=20, pady=(20, 10))

        frame_fg_color = "transparent" 
        
        self.add_workout_frame = customtkinter.CTkFrame(self.main_app_frame, corner_radius=10, fg_color=frame_fg_color)
        self.view_workouts_frame = customtkinter.CTkFrame(self.main_app_frame, corner_radius=10, fg_color=frame_fg_color)
        self.analyzer_frame = customtkinter.CTkFrame(self.main_app_frame, corner_radius=10, fg_color=frame_fg_color)
        self.goals_frame = customtkinter.CTkFrame(self.main_app_frame, corner_radius=10, fg_color=frame_fg_color)
        self.metrics_frame = customtkinter.CTkFrame(self.main_app_frame, corner_radius=10, fg_color=frame_fg_color)


        self.current_content_frame = None

        self.setup_add_workout_ui()
        self.setup_view_workouts_ui()
        self.setup_analyzer_ui()
        self.setup_goals_ui()
        self.setup_metrics_ui()

        self.current_content_frame = self.view_workouts_frame
        self.view_workouts_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.highlight_active_button(self.view_workouts_button)
        self.load_workouts() 

    def logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to log out?"):
            self.user_id = None
            self.username = None
            self.main_app_frame.destroy()
            
            self.main_app_frame = customtkinter.CTkFrame(self, fg_color="transparent")
            self.login_frame = customtkinter.CTkFrame(self, fg_color="transparent")
            
            self.login_frame.place(relx=0.5, rely=0.5, anchor=tkinter.CENTER)
            self.setup_login_ui()


    def setup_add_workout_ui(self):
        self.add_workout_frame.grid_columnconfigure(1, weight=1)
        self.add_workout_frame.grid_columnconfigure(3, weight=1)

        title = customtkinter.CTkLabel(self.add_workout_frame, text="Log a New Workout", font=customtkinter.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, padx=20, pady=20, sticky="ew")

        workout_list = [
            "Weightlifting", "Powerlifting", "Bodybuilding", "CrossFit", "HIIT", 
            "Running (Treadmill)", "Running (Outdoor)", "Cycling (Indoor)", "Cycling (Outdoor)",
            "Swimming", "Yoga", "Pilates", "Stretching", "Rowing", "Stair Climbing",
            "Boxing", "Kickboxing", "Dancing", "Zumba", "Walking", "Hiking", "Other"
        ]

        template_frame = customtkinter.CTkFrame(self.add_workout_frame)
        template_frame.grid(row=1, column=2, columnspan=2, padx=20, pady=10, sticky="nsew")
        template_frame.grid_columnconfigure(1, weight=1)

        template_label = customtkinter.CTkLabel(template_frame, text="Load Template:", font=customtkinter.CTkFont(weight="bold"))
        template_label.grid(row=0, column=0, padx=10, pady=(10,5), sticky="w")
        
        self.template_optionmenu = customtkinter.CTkOptionMenu(template_frame, values=["(None)"], command=self.load_template_data)
        self.template_optionmenu.grid(row=0, column=1, padx=10, pady=(10,5), sticky="ew")
        
        save_template_button = customtkinter.CTkButton(template_frame, text="Save as Template", command=self.save_as_template)
        save_template_button.grid(row=1, column=0, columnspan=2, padx=10, pady=(5,10), sticky="ew")
        
        self.load_template_names()
        
        fields_frame = customtkinter.CTkFrame(self.add_workout_frame)
        fields_frame.grid(row=1, column=0, columnspan=2, rowspan=5, padx=20, pady=10, sticky="nsew")
        fields_frame.grid_columnconfigure(1, weight=1)

        customtkinter.CTkLabel(fields_frame, text="Date:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.workout_date_entry = customtkinter.CTkEntry(fields_frame)
        self.workout_date_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.workout_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))

        customtkinter.CTkLabel(fields_frame, text="Workout Type:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.workout_type_entry = customtkinter.CTkOptionMenu(fields_frame, values=workout_list, command=self.toggle_weightlifting_fields)
        self.workout_type_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        self.workout_type_entry.set("Weightlifting")

        customtkinter.CTkLabel(fields_frame, text="Duration (min):").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.duration_entry = customtkinter.CTkEntry(fields_frame, placeholder_text="e.g., 60")
        self.duration_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(fields_frame, text="Calories Burned:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.calories_entry = customtkinter.CTkEntry(fields_frame, placeholder_text="e.g., 300")
        self.calories_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")
        
        self.weightlifting_fields_frame = customtkinter.CTkFrame(fields_frame, fg_color="transparent")
        
        customtkinter.CTkLabel(self.weightlifting_fields_frame, text="Sets:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.sets_entry = customtkinter.CTkEntry(self.weightlifting_fields_frame, placeholder_text="e.g., 3")
        self.sets_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(self.weightlifting_fields_frame, text="Reps:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.reps_entry = customtkinter.CTkEntry(self.weightlifting_fields_frame, placeholder_text="e.g., 10")
        self.reps_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(self.weightlifting_fields_frame, text="Weight (kg/lbs):").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.weight_entry = customtkinter.CTkEntry(self.weightlifting_fields_frame, placeholder_text="e.g., 50")
        self.weight_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(fields_frame, text="Notes:").grid(row=4, column=0, padx=5, pady=5, sticky="nw")
        self.notes_entry = customtkinter.CTkTextbox(fields_frame, height=120)
        self.notes_entry.grid(row=4, column=1, padx=5, pady=5, sticky="ew")

        submit_button = customtkinter.CTkButton(fields_frame, text="Add Workout", command=self.add_workout)
        submit_button.grid(row=7, column=0, columnspan=2, padx=5, pady=10, sticky="ew")
        
        self.toggle_weightlifting_fields(self.workout_type_entry.get())

    def toggle_weightlifting_fields(self, workout_type):
        if workout_type in ["Weightlifting", "Powerlifting", "Bodybuilding", "CrossFit"]:
            self.weightlifting_fields_frame.grid(row=6, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
            self.weightlifting_fields_frame.grid_columnconfigure(1, weight=1)
        else:
            self.weightlifting_fields_frame.grid_forget()

    def load_template_names(self):
        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT template_name FROM workout_templates WHERE user_id = ?", (self.user_id,))
        templates = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        values = ["(None)"] + templates if templates else ["(None)"]
        self.template_optionmenu.configure(values=values)
        self.template_optionmenu.set("(None)")

    def load_template_data(self, template_name):
        if template_name == "(None)":
            self.clear_add_workout_fields()
            return
        
        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT workout_type, duration, calories, notes, sets, reps, weight FROM workout_templates WHERE user_id = ? AND template_name = ?", (self.user_id, template_name))
        template_data = cursor.fetchone()
        conn.close()

        if template_data:
            self.workout_date_entry.delete(0, tkinter.END)
            self.workout_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
            
            self.workout_type_entry.set(template_data[0])
            self.duration_entry.delete(0, tkinter.END)
            self.duration_entry.insert(0, str(template_data[1]) if template_data[1] is not None else "")
            self.calories_entry.delete(0, tkinter.END)
            self.calories_entry.insert(0, str(template_data[2]) if template_data[2] is not None else "")
            self.notes_entry.delete("1.0", tkinter.END)
            self.notes_entry.insert("1.0", template_data[3] if template_data[3] is not None else "")

            self.sets_entry.delete(0, tkinter.END)
            self.sets_entry.insert(0, str(template_data[4]) if template_data[4] is not None else "")
            self.reps_entry.delete(0, tkinter.END)
            self.reps_entry.insert(0, str(template_data[5]) if template_data[5] is not None else "")
            self.weight_entry.delete(0, tkinter.END)
            self.weight_entry.insert(0, str(template_data[6]) if template_data[6] is not None else "")

            self.toggle_weightlifting_fields(template_data[0])

    def save_as_template(self):
        workout_type = self.workout_type_entry.get()
        duration = self.duration_entry.get()
        calories = self.calories_entry.get()
        notes = self.notes_entry.get("1.0", "end-1c")
        sets = self.sets_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else ""
        reps = self.reps_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else ""
        weight = self.weight_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else ""

        template_name = customtkinter.CTkInputDialog(text="Enter template name:", title="Save Workout as Template").get_input()
        
        if template_name:
            try:
                conn = sqlite3.connect('fitness_data.db')
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO workout_templates (user_id, template_name, workout_type, duration, calories, notes, sets, reps, weight)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (self.user_id, template_name, workout_type,
                      int(duration) if duration.isdigit() else None,
                      int(calories) if calories.isdigit() else None,
                      notes if notes else None,
                      int(sets) if sets and sets.isdigit() else None,
                      int(reps) if reps and reps.isdigit() else None,
                      float(weight) if weight and (weight.replace('.', '', 1).isdigit()) else None))
                conn.commit()
                conn.close()
                messagebox.showinfo("Success", f"Template '{template_name}' saved successfully!")
                self.load_template_names()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "A template with this name already exists.")
            except ValueError:
                messagebox.showerror("Error", "Invalid number format for duration, calories, sets, reps, or weight.")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save template: {e}")

    def setup_view_workouts_ui(self):
        self.view_workouts_frame.grid_rowconfigure(1, weight=1)
        self.view_workouts_frame.grid_columnconfigure(0, weight=1)

        title = customtkinter.CTkLabel(self.view_workouts_frame, text="Workout History", font=customtkinter.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, padx=20, pady=20, sticky="w")

        list_card_frame = customtkinter.CTkFrame(self.view_workouts_frame)
        list_card_frame.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")
        list_card_frame.grid_columnconfigure(0, weight=1)
        list_card_frame.grid_rowconfigure(1, weight=1)

        header_frame = customtkinter.CTkFrame(list_card_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=10, pady=(5, 0), sticky="ew")
        header_frame.grid_columnconfigure((1, 2), weight=2)
        header_frame.grid_columnconfigure((3, 4, 5, 6, 7), weight=1)
        header_frame.grid_columnconfigure(8, weight=3)
        header_frame.grid_columnconfigure(9, weight=1)

        header_font = customtkinter.CTkFont(weight="bold")
        customtkinter.CTkLabel(header_frame, text="Date", font=header_font).grid(row=0, column=1, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Type", font=header_font).grid(row=0, column=2, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Duration", font=header_font).grid(row=0, column=3, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Calories", font=header_font).grid(row=0, column=4, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Sets", font=header_font).grid(row=0, column=5, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Reps", font=header_font).grid(row=0, column=6, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Weight", font=header_font).grid(row=0, column=7, sticky="w")
        customtkinter.CTkLabel(header_frame, text="Notes", font=header_font).grid(row=0, column=8, sticky="w")
        
        self.workout_list_frame = customtkinter.CTkScrollableFrame(list_card_frame, fg_color="transparent")
        self.workout_list_frame.grid(row=1, column=0, padx=0, pady=0, sticky="nsew")
        self.workout_list_frame.grid_columnconfigure(0, weight=1)

    def setup_analyzer_ui(self):
        self.analyzer_frame.grid_rowconfigure(2, weight=1)
        self.analyzer_frame.grid_columnconfigure(0, weight=1)

        title = customtkinter.CTkLabel(self.analyzer_frame, text="Fitness Analysis", font=customtkinter.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, padx=20, pady=20, sticky="w")
        
        stats_frame = customtkinter.CTkFrame(self.analyzer_frame)
        stats_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        stats_frame.grid_columnconfigure((0,1,2), weight=1)

        self.total_workouts_label = customtkinter.CTkLabel(stats_frame, text="Total Workouts:\n0", font=customtkinter.CTkFont(size=18, weight="bold"))
        self.total_workouts_label.grid(row=0, column=0, padx=10, pady=10)

        self.total_duration_label = customtkinter.CTkLabel(stats_frame, text="Total Duration (min):\n0", font=customtkinter.CTkFont(size=18, weight="bold"))
        self.total_duration_label.grid(row=0, column=1, padx=10, pady=10)

        self.total_calories_label = customtkinter.CTkLabel(stats_frame, text="Total Calories Burned:\n0", font=customtkinter.CTkFont(size=18, weight="bold"))
        self.total_calories_label.grid(row=0, column=2, padx=10, pady=10)

        self.plot_frame = customtkinter.CTkFrame(self.analyzer_frame)
        self.plot_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")
        
        self.plot_type_var = tkinter.StringVar(value="duration_over_time")
        plot_options_frame = customtkinter.CTkFrame(self.plot_frame)
        plot_options_frame.pack(pady=5)
        
        customtkinter.CTkRadioButton(plot_options_frame, text="Duration Over Time", variable=self.plot_type_var, value="duration_over_time", command=self.update_analyzer).pack(side="left", padx=10)
        customtkinter.CTkRadioButton(plot_options_frame, text="Workout Type Distribution", variable=self.plot_type_var, value="workout_type_dist", command=self.update_analyzer).pack(side="left", padx=10)
        customtkinter.CTkRadioButton(plot_options_frame, text="Calories by Type", variable=self.plot_type_var, value="calories_by_type", command=self.update_analyzer).pack(side="left", padx=10)

        self.fig, self.ax = plt.subplots()
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.plot_frame)
        self.update_plot_style() 
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack(side=tkinter.TOP, fill=tkinter.BOTH, expand=True)

    def setup_goals_ui(self):
        self.goals_frame.grid_columnconfigure(0, weight=1)
        self.goals_frame.grid_rowconfigure(2, weight=1)

        title = customtkinter.CTkLabel(self.goals_frame, text="Fitness Goals", font=customtkinter.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, padx=20, pady=20, sticky="ew")

        add_goal_frame = customtkinter.CTkFrame(self.goals_frame)
        add_goal_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        add_goal_frame.grid_columnconfigure(1, weight=1)

        customtkinter.CTkLabel(add_goal_frame, text="Goal Type:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.goal_type_optionmenu = customtkinter.CTkOptionMenu(add_goal_frame, values=["Workouts per week", "Calories per week", "Duration per week"])
        self.goal_type_optionmenu.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(add_goal_frame, text="Target Value:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.goal_target_entry = customtkinter.CTkEntry(add_goal_frame, placeholder_text="e.g., 5 (for workouts), 2000 (for calories)")
        self.goal_target_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        add_goal_button = customtkinter.CTkButton(add_goal_frame, text="Add Goal", command=self.add_goal)
        add_goal_button.grid(row=2, column=1, padx=5, pady=10, sticky="e")
        
        self.style = ttk.Style()
        self.update_treeview_style()
        
        goals_tree_frame = customtkinter.CTkFrame(self.goals_frame)
        goals_tree_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")
        goals_tree_frame.grid_columnconfigure(0, weight=1)
        goals_tree_frame.grid_rowconfigure(0, weight=1)
        
        self.goals_tree = ttk.Treeview(goals_tree_frame, columns=("ID", "Goal Type", "Target", "Current Progress", "Achieved"), show='headings')
        self.goals_tree.heading("ID", text="ID")
        self.goals_tree.heading("Goal Type", text="Goal Type")
        self.goals_tree.heading("Target", text="Target")
        self.goals_tree.heading("Current Progress", text="Progress (This Week)")
        self.goals_tree.heading("Achieved", text="Achieved?")
        
        self.goals_tree.column("ID", width=40, anchor='center')
        self.goals_tree.column("Goal Type", width=180)
        self.goals_tree.column("Target", width=100, anchor='center')
        self.goals_tree.column("Current Progress", width=150, anchor='center')
        self.goals_tree.column("Achieved", width=100, anchor='center')

        self.goals_tree.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")

        goals_scrollbar = customtkinter.CTkScrollbar(goals_tree_frame, command=self.goals_tree.yview)
        goals_scrollbar.grid(row=0, column=1, padx=(0,5), pady=5, sticky='ns')
        self.goals_tree.configure(yscrollcommand=goals_scrollbar.set)

        delete_goal_button = customtkinter.CTkButton(goals_tree_frame, text="🗑️ Delete Goal", command=self.delete_goal, fg_color="#D32F2F", hover_color="#B71C1C")
        delete_goal_button.grid(row=1, column=0, padx=5, pady=10, sticky="e")

    def setup_metrics_ui(self):
        self.metrics_frame.grid_columnconfigure(0, weight=1)
        self.metrics_frame.grid_rowconfigure(3, weight=1) 

        title = customtkinter.CTkLabel(self.metrics_frame, text="Body Metrics Tracker", font=customtkinter.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, padx=20, pady=20, sticky="ew")

        add_metric_frame = customtkinter.CTkFrame(self.metrics_frame)
        add_metric_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        add_metric_frame.grid_columnconfigure(1, weight=1)

        customtkinter.CTkLabel(add_metric_frame, text="Date:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.metric_date_entry = customtkinter.CTkEntry(add_metric_frame)
        self.metric_date_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.metric_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))

        customtkinter.CTkLabel(add_metric_frame, text="Weight (kg/lbs):").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.metric_weight_entry = customtkinter.CTkEntry(add_metric_frame, placeholder_text="e.g., 75.5")
        self.metric_weight_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        customtkinter.CTkLabel(add_metric_frame, text="Body Fat %:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.metric_bf_entry = customtkinter.CTkEntry(add_metric_frame, placeholder_text="e.g., 15.2 (optional)")
        self.metric_bf_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")
        
        customtkinter.CTkLabel(add_metric_frame, text="Notes:").grid(row=3, column=0, padx=5, pady=5, sticky="nw")
        self.metric_notes_entry = customtkinter.CTkTextbox(add_metric_frame, height=50)
        self.metric_notes_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")


        add_metric_button = customtkinter.CTkButton(add_metric_frame, text="Add Metric", command=self.add_body_metric)
        add_metric_button.grid(row=4, column=1, padx=5, pady=10, sticky="e")
        
        self.metrics_plot_frame = customtkinter.CTkFrame(self.metrics_frame)
        self.metrics_plot_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew") 
        
        self.metrics_fig, self.metrics_ax = plt.subplots()
        self.metrics_canvas = FigureCanvasTkAgg(self.metrics_fig, master=self.metrics_plot_frame)
        self.update_plot_style()
        self.metrics_canvas_widget = self.metrics_canvas.get_tk_widget()
        self.metrics_canvas_widget.pack(side=tkinter.TOP, fill=tkinter.BOTH, expand=True)

        self.metric_plot_type_var = tkinter.StringVar(value="weight_over_time")
        metric_plot_options_frame = customtkinter.CTkFrame(self.metrics_plot_frame)
        metric_plot_options_frame.pack(pady=5)
        
        customtkinter.CTkRadioButton(metric_plot_options_frame, text="Weight Over Time", variable=self.metric_plot_type_var, value="weight_over_time", command=self.update_metrics_plot).pack(side="left", padx=10)
        customtkinter.CTkRadioButton(metric_plot_options_frame, text="Body Fat % Over Time", variable=self.metric_plot_type_var, value="bf_over_time", command=self.update_metrics_plot).pack(side="left", padx=10)
    
        self.metrics_plot_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")
        
    def switch_frame(self, new_frame):
        if self.current_content_frame and self.current_content_frame is not new_frame:
            self.current_content_frame.grid_forget()

        self.current_content_frame = new_frame
        self.current_content_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")

    def show_add_workout_frame(self):
        self.switch_frame(self.add_workout_frame)
        self.highlight_active_button(self.add_workout_button)
        self.load_template_names()

    def show_view_workouts_frame(self):
        self.switch_frame(self.view_workouts_frame)
        self.highlight_active_button(self.view_workouts_button)
        self.load_workouts()

    def show_analyzer_frame(self):
        self.switch_frame(self.analyzer_frame)
        self.highlight_active_button(self.analyzer_button)
        self.update_analyzer()

    def show_goals_frame(self):
        self.switch_frame(self.goals_frame)
        self.highlight_active_button(self.goals_button)
        self.load_goals()
        
    def show_metrics_frame(self):
        self.switch_frame(self.metrics_frame)
        self.highlight_active_button(self.metrics_button)
        self.update_metrics_plot()

    def highlight_active_button(self, active_button):
        active_color = customtkinter.ThemeManager.theme["CTkButton"]["fg_color"]
        default_color = "transparent"
        
        for button in self.sidebar_buttons:
            if button is active_button:
                button.configure(fg_color=active_color)
            else:
                button.configure(fg_color=default_color)

    def change_appearance_mode_event(self, new_appearance_mode: str):
        customtkinter.set_appearance_mode(new_appearance_mode)
        self.current_theme = new_appearance_mode 
        
        self.update_treeview_style()
        self.update_plot_style()
        
        if hasattr(self, 'ax') and self.ax:
            self.ax.clear()
            self.update_analyzer()
        
        if hasattr(self, 'metrics_ax') and self.metrics_ax:
            self.metrics_ax.clear()
            self.update_metrics_plot()

    def update_treeview_style(self):
        if not hasattr(self, 'style'):
            self.style = ttk.Style()
            
        mode = customtkinter.get_appearance_mode()
        
        bg_color = customtkinter.ThemeManager.theme["CTkFrame"]["fg_color"][1 if mode == "Dark" else 0]
        fg_color = "white" if mode == "Dark" else "black"
        field_bg = customtkinter.ThemeManager.theme["CTkFrame"]["top_fg_color"][1 if mode == "Dark" else 0]
        header_bg = "#565b5e" if mode == "Dark" else "#d0d0d0"
        
        self.style.theme_use("default") 
        
        self.style.configure("Treeview", background=bg_color, foreground=fg_color, rowheight=25, fieldbackground=field_bg, borderwidth=0)
        self.style.map('Treeview', background=[('selected', customtkinter.ThemeManager.theme["CTkButton"]["fg_color"][0])])
        self.style.configure("Treeview.Heading", background=header_bg, foreground=fg_color, relief="flat", font=('Calibri', 10, 'bold'))
        self.style.map("Treeview.Heading", background=[('active', customtkinter.ThemeManager.theme["CTkButton"]["hover_color"][0])])

    def update_plot_style(self):
        mode = customtkinter.get_appearance_mode()
        
        face_color = "none"
        tick_color = "white" if mode == "Dark" else "black"
        label_color = "white" if mode == "Dark" else "black"
        grid_color = "gray" if mode == "Dark" else "lightgray"
        
        for fig, ax in [(self.fig, self.ax), (self.metrics_fig, self.metrics_ax)]:
            if fig is None or ax is None:
                continue
                
            fig.patch.set_facecolor(face_color)
            ax.set_facecolor(face_color)
            
            ax.tick_params(axis='x', colors=tick_color)
            ax.tick_params(axis='y', colors=tick_color)
            ax.xaxis.label.set_color(label_color)
            ax.yaxis.label.set_color(label_color)
            
            if ax.title.get_text():
                ax.title.set_color(label_color)
            if fig._suptitle:
                 fig._suptitle.set_color(label_color)

            for spine in ax.spines.values():
                spine.set_edgecolor(tick_color)
            ax.grid(True, axis='y', linestyle='--', alpha=0.6, color=grid_color)
            ax.grid(True, axis='x', linestyle='--', alpha=0.3, color=grid_color)

    def add_workout(self):
        date = self.workout_date_entry.get()
        workout_type = self.workout_type_entry.get()
        duration = self.duration_entry.get()
        calories = self.calories_entry.get()
        notes = self.notes_entry.get("1.0", "end-1c")
        
        sets = self.sets_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else None
        reps = self.reps_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else None
        weight = self.weight_entry.get() if self.weightlifting_fields_frame.winfo_ismapped() else None

        if not duration:
            messagebox.showerror("Error", "Duration is required.")
            return
            
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error", "Invalid date format. Please use YYYY-MM-DD.")
            return
            
        try:
            duration = int(duration)
            calories = int(calories) if calories else None
            sets = int(sets) if sets else None
            reps = int(reps) if reps else None
            weight = float(weight) if weight else None
        except ValueError:
            messagebox.showerror("Error", "Duration, Calories, Sets, Reps must be whole numbers. Weight must be a number.")
            return

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO workouts (user_id, date, workout_type, duration, calories, notes, sets, reps, weight)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (self.user_id, date, workout_type, duration, calories, notes, sets, reps, weight))
        conn.commit()
        conn.close()

        messagebox.showinfo("Success", "Workout added successfully!")
        self.clear_add_workout_fields()
        
        if self.current_content_frame == self.view_workouts_frame:
            self.load_workouts() 
        if self.current_content_frame == self.goals_frame:
            self.load_goals() 

    def clear_add_workout_fields(self):
        self.workout_date_entry.delete(0, 'end')
        self.workout_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.workout_type_entry.set("Weightlifting")
        self.duration_entry.delete(0, 'end')
        self.calories_entry.delete(0, 'end')
        self.notes_entry.delete("1.0", 'end')
        self.sets_entry.delete(0, 'end')
        self.reps_entry.delete(0, 'end')
        self.weight_entry.delete(0, 'end')
        self.toggle_weightlifting_fields("Weightlifting")
        self.template_optionmenu.set("(None)")

    def load_workouts(self):
        for widget in self.workout_list_frame.winfo_children():
            widget.destroy()

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, date, workout_type, duration, calories, sets, reps, weight, notes FROM workouts WHERE user_id = ? ORDER BY date DESC, id DESC", (self.user_id,))
        rows = cursor.fetchall()
        conn.close()
        
        if not rows:
            empty_label = customtkinter.CTkLabel(self.workout_list_frame, 
                                                 text="No workouts logged yet.\nClick '➕ Add Workout' to get started!",
                                                 font=customtkinter.CTkFont(size=16),
                                                 text_color="gray60")
            empty_label.pack(pady=50)
            return

        for row in rows:
            workout_id, date, w_type, duration, cals, sets, reps, weight, notes = row
            
            row_frame = customtkinter.CTkFrame(self.workout_list_frame, fg_color="transparent")
            row_frame.grid(padx=10, pady=5, sticky="ew")
            
            row_frame.grid_columnconfigure((1, 2), weight=2)
            row_frame.grid_columnconfigure((3, 4, 5, 6, 7), weight=1)
            row_frame.grid_columnconfigure(8, weight=3)
            row_frame.grid_columnconfigure(9, weight=1)

            customtkinter.CTkLabel(row_frame, text=date).grid(row=0, column=1, sticky="w")
            customtkinter.CTkLabel(row_frame, text=w_type, anchor="w").grid(row=0, column=2, sticky="ew")
            customtkinter.CTkLabel(row_frame, text=duration).grid(row=0, column=3, sticky="w")
            customtkinter.CTkLabel(row_frame, text=cals if cals is not None else "-").grid(row=0, column=4, sticky="w")
            customtkinter.CTkLabel(row_frame, text=sets if sets is not None else "-").grid(row=0, column=5, sticky="w")
            customtkinter.CTkLabel(row_frame, text=reps if reps is not None else "-").grid(row=0, column=6, sticky="w")
            customtkinter.CTkLabel(row_frame, text=weight if weight is not None else "-").grid(row=0, column=7, sticky="w")
            
            notes_label = customtkinter.CTkLabel(row_frame, text=notes if notes else "-", anchor="w", justify="left")
            notes_label.grid(row=0, column=8, sticky="ew")
            
            delete_button = customtkinter.CTkButton(row_frame, text="🗑️", width=30,
                                                    fg_color="#D32F2F", hover_color="#B71C1C",
                                                    command=lambda id=workout_id: self.delete_workout(id))
            delete_button.grid(row=0, column=9, padx=(5,0), sticky="e")

    def delete_workout(self, workout_id):
        if not workout_id:
            return

        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this workout?"):
            conn = sqlite3.connect('fitness_data.db')
            cursor = conn.cursor()
            cursor.execute("DELETE FROM workouts WHERE id = ? AND user_id = ?", (workout_id, self.user_id))
            conn.commit()
            conn.close()
            
            self.load_workouts()
            self.load_goals()
            
    def animate_value(self, label, final_value, label_text):
        try:
            current_val_text = label.cget("text").split('\n')
            current_val = int(float(current_val_text[1])) if len(current_val_text) > 1 else 0
        except (ValueError, IndexError):
            current_val = 0
            
        final_value = int(final_value) if isinstance(final_value, (int, float)) else 0

        if current_val == final_value:
            label.configure(text=f"{label_text}\n{final_value}")
            return
            
        step = max(1, (final_value - current_val) // 10) if final_value > current_val else min(-1, (final_value - current_val) // 10)
        if step == 0 and final_value != current_val:
             step = 1 if final_value > current_val else -1

        def count_up(current_val_anim):
            if (step > 0 and current_val_anim < final_value) or \
               (step < 0 and current_val_anim > final_value):
                next_val = min(current_val_anim + step, final_value) if step > 0 else max(current_val_anim + step, final_value)
                label.configure(text=f"{label_text}\n{next_val}")
                self.after(25, count_up, next_val)
            else:
                label.configure(text=f"{label_text}\n{final_value}")

        count_up(current_val)

    def update_analyzer(self):
        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*), SUM(duration), SUM(calories) FROM workouts WHERE user_id = ?", (self.user_id,))
        stats = cursor.fetchone()
        conn.close()
        
        total_workouts, total_duration, total_calories = stats[0] or 0, stats[1] or 0, stats[2] or 0
        
        self.animate_value(self.total_workouts_label, total_workouts, "Total Workouts:")
        self.animate_value(self.total_duration_label, total_duration, "Total Duration (min):")
        self.animate_value(self.total_calories_label, total_calories, "Total Calories Burned:")

        self.ax.clear()
        self.update_plot_style()

        plot_type = self.plot_type_var.get()

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()

        if plot_type == "duration_over_time":
            cursor.execute("SELECT date, duration FROM workouts WHERE user_id = ? ORDER BY date ASC LIMIT 30", (self.user_id,))
            data = cursor.fetchall()
            if data:
                dates = [datetime.strptime(d[0], "%Y-%m-%d").strftime("%b %d") for d in data]
                durations = [d[1] for d in data]
                self.ax.plot(dates, durations, marker='o', linestyle='-', color=customtkinter.ThemeManager.theme["CTkButton"]["fg_color"][0])
                self.ax.set_ylabel('Duration (minutes)')
                self.ax.set_xlabel('Date')
                self.fig.suptitle('Workout Duration (Last 30 entries)', fontsize=16, color=self.get_text_color())
                plt.setp(self.ax.get_xticklabels(), rotation=45, ha="right")
            else:
                self.ax.text(0.5, 0.5, "No workout data to display.", ha='center', va='center', fontsize=14, color=self.get_text_color())

        elif plot_type == "workout_type_dist":
            cursor.execute("SELECT workout_type, COUNT(*) FROM workouts WHERE user_id = ? GROUP BY workout_type", (self.user_id,))
            data = cursor.fetchall()
            if data:
                labels = [d[0] for d in data]
                sizes = [d[1] for d in data]
                
                prop_cycle = plt.rcParams['axes.prop_cycle']
                colors = prop_cycle.by_key()['color']
                
                self.ax.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, 
                            textprops={'color': self.get_text_color()}, colors=colors)
                self.ax.axis('equal') 
                self.fig.suptitle('Workout Type Distribution', fontsize=16, color=self.get_text_color())
            else:
                self.ax.text(0.5, 0.5, "No workout data to display.", ha='center', va='center', fontsize=14, color=self.get_text_color())

        elif plot_type == "calories_by_type":
            cursor.execute("SELECT workout_type, SUM(calories) FROM workouts WHERE user_id = ? AND calories IS NOT NULL GROUP BY workout_type ORDER BY SUM(calories) DESC", (self.user_id,))
            data = cursor.fetchall()
            if data:
                workout_types = [d[0] for d in data]
                calories_sum = [d[1] for d in data]
                
                self.ax.bar(workout_types, calories_sum, color=customtkinter.ThemeManager.theme["CTkButton"]["fg_color"][0])
                self.ax.set_ylabel('Total Calories Burned')
                self.ax.set_xlabel('Workout Type')
                self.fig.suptitle('Total Calories Burned by Workout Type', fontsize=16, color=self.get_text_color())
                plt.setp(self.ax.get_xticklabels(), rotation=45, ha="right")
            else:
                self.ax.text(0.5, 0.5, "No calorie data to display.", ha='center', va='center', fontsize=14, color=self.get_text_color())


        conn.close()
        self.fig.tight_layout(rect=[0, 0.03, 1, 0.95])
        self.canvas.draw()
        
    def get_text_color(self):
        return "white" if customtkinter.get_appearance_mode() == "Dark" else "black"

    def add_goal(self):
        goal_type = self.goal_type_optionmenu.get()
        target_value_str = self.goal_target_entry.get()

        if not target_value_str.isdigit():
            messagebox.showerror("Error", "Target value must be a whole number.")
            return

        target_value = int(target_value_str)
        start_date = datetime.now().strftime("%Y-%m-%d")

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO goals (user_id, goal_type, target_value, start_date) VALUES (?, ?, ?, ?)",
                       (self.user_id, goal_type, target_value, start_date))
        conn.commit()
        conn.close()
        messagebox.showinfo("Success", "Goal added successfully!")
        self.goal_target_entry.delete(0, tkinter.END)
        self.load_goals()

    def get_all_weekly_progress(self):
        today = datetime.now().date()
        start_of_week = today - timedelta(days=today.weekday())
        
        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*), SUM(calories), SUM(duration) 
            FROM workouts 
            WHERE user_id = ? AND date >= ?
        """, (self.user_id, start_of_week.strftime("%Y-%m-%d")))
        
        data = cursor.fetchone()
        conn.close()
        
        return {
            "Workouts per week": data[0] or 0,
            "Calories per week": data[1] or 0,
            "Duration per week": data[2] or 0
        }

    def load_goals(self):
        for item in self.goals_tree.get_children():
            self.goals_tree.delete(item)

        progress_data = self.get_all_weekly_progress()

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, goal_type, target_value FROM goals WHERE user_id = ?", (self.user_id,))
        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            goal_id, goal_type, target_value = row
            current_progress = progress_data.get(goal_type, 0)
            achieved = "✅" if current_progress >= target_value else "❌"
            self.goals_tree.insert("", "end", values=(goal_id, goal_type, target_value, current_progress, achieved))

    def delete_goal(self):
        selected_item = self.goals_tree.selection()
        if not selected_item:
            messagebox.showwarning("Warning", "Please select a goal to delete.")
            return

        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this goal?"):
            goal_id = self.goals_tree.item(selected_item)['values'][0]
            conn = sqlite3.connect('fitness_data.db')
            cursor = conn.cursor()
            cursor.execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (goal_id, self.user_id))
            conn.commit()
            conn.close()
            self.load_goals()
            messagebox.showinfo("Success", "Goal deleted successfully.")

    def add_body_metric(self):
        date = self.metric_date_entry.get()
        weight_str = self.metric_weight_entry.get()
        bf_str = self.metric_bf_entry.get()
        notes = self.metric_notes_entry.get("1.0", "end-1c")

        if not weight_str:
            messagebox.showerror("Error", "Weight is required to add a body metric.")
            return
            
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error", "Invalid date format. Please use YYYY-MM-DD.")
            return
        
        try:
            weight = float(weight_str)
            body_fat_percentage = float(bf_str) if bf_str else None
        except ValueError:
            messagebox.showerror("Error", "Weight and Body Fat % must be numbers.")
            return

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO body_metrics (user_id, date, weight, body_fat_percentage, notes) VALUES (?, ?, ?, ?, ?)",
                       (self.user_id, date, weight, body_fat_percentage, notes))
        conn.commit()
        conn.close()
        messagebox.showinfo("Success", "Body metric added successfully!")
        
        self.metric_date_entry.delete(0, tkinter.END)
        self.metric_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.metric_weight_entry.delete(0, tkinter.END)
        self.metric_bf_entry.delete(0, tkinter.END)
        self.metric_notes_entry.delete("1.0", tkinter.END)
        
        self.update_metrics_plot()

    def update_metrics_plot(self):
        if not hasattr(self, 'metrics_ax') or not self.metrics_ax:
            return
            
        self.metrics_ax.clear()
        self.update_plot_style()

        plot_type = self.metric_plot_type_var.get()

        conn = sqlite3.connect('fitness_data.db')
        cursor = conn.cursor()
        
        if plot_type == "weight_over_time":
            cursor.execute("SELECT date, weight FROM body_metrics WHERE user_id = ? AND weight IS NOT NULL ORDER BY date ASC", (self.user_id,))
            data = cursor.fetchall()
            if data:
                dates = [datetime.strptime(d[0], "%Y-%m-%d").strftime("%b %d") for d in data]
                weights = [d[1] for d in data]
                self.metrics_ax.plot(dates, weights, marker='o', linestyle='-', color=customtkinter.ThemeManager.theme["CTkButton"]["fg_color"][0])
                self.metrics_ax.set_ylabel('Weight (kg/lbs)')
                self.metrics_ax.set_xlabel('Date')
                self.metrics_fig.suptitle('Weight Over Time', fontsize=16, color=self.get_text_color())
                plt.setp(self.metrics_ax.get_xticklabels(), rotation=45, ha="right")
            else:
                self.metrics_ax.text(0.5, 0.5, "No weight data to display.", ha='center', va='center', fontsize=14, color=self.get_text_color())

        elif plot_type == "bf_over_time":
            cursor.execute("SELECT date, body_fat_percentage FROM body_metrics WHERE user_id = ? AND body_fat_percentage IS NOT NULL ORDER BY date ASC", (self.user_id,))
            data = cursor.fetchall()
            if data:
                dates = [datetime.strptime(d[0], "%Y-%m-%d").strftime("%b %d") for d in data]
                bfs = [d[1] for d in data]
                self.metrics_ax.plot(dates, bfs, marker='o', linestyle='-', color=customtkinter.ThemeManager.theme["CTkButton"]["fg_color"][0])
                self.metrics_ax.set_ylabel('Body Fat Percentage (%)')
                self.metrics_ax.set_xlabel('Date')
                self.metrics_fig.suptitle('Body Fat Percentage Over Time', fontsize=16, color=self.get_text_color())
                plt.setp(self.metrics_ax.get_xticklabels(), rotation=45, ha="right")
            else:
                self.metrics_ax.text(0.5, 0.5, "No body fat data to display.", ha='center', va='center', fontsize=14, color=self.get_text_color())

        conn.close()
        self.metrics_fig.tight_layout(rect=[0, 0.03, 1, 0.95])
        self.metrics_canvas.draw()
        
    def threaded_task(self, button, task_func):
        original_text = button.cget("text")
        button.configure(state="disabled", text="Processing...")
        
        def _task_wrapper():
            try:
                task_func()
            except Exception as e:
                print(f"Error in threaded task: {e}")
                self.ui_queue.put(lambda: messagebox.showerror("Error", f"An unexpected error occurred: {e}"))
            finally:
                self.ui_queue.put(lambda: button.configure(state="normal", text=original_text)) 

        threading.Thread(target=_task_wrapper, daemon=True).start()

    def export_data(self):
        if not self.user_id:
            messagebox.showerror("Error", "Please log in to export data.")
            return
            
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Workout Data"
        )
        if not file_path: 
            return 

        def _task():
            conn = sqlite3.connect('fitness_data.db')
            try:
                with open(file_path, 'w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file)
                    cursor = conn.cursor()
                    cursor.execute("PRAGMA table_info(workouts)")
                    writer.writerow([info[1] for info in cursor.fetchall()])
                    cursor.execute("SELECT * FROM workouts WHERE user_id = ?", (self.user_id,))
                    writer.writerows(cursor.fetchall())
                self.ui_queue.put(lambda: messagebox.showinfo("Success", f"Data exported to {file_path}"))
            except Exception as e:
                self.ui_queue.put(lambda: messagebox.showerror("Export Error", f"Failed to export data: {e}"))
            finally:
                conn.close()

        self.threaded_task(self.export_button, _task)


    def backup_database(self):
        backup_dir = filedialog.askdirectory(title="Select Backup Directory")
        if not backup_dir: 
            return 

        def _task():
            try:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = os.path.join(backup_dir, f'fitness_data_backup_{timestamp}.db')
                shutil.copyfile('fitness_data.db', backup_path)
                self.ui_queue.put(lambda: messagebox.showinfo("Success", f"Database backed up to {backup_path}"))
            except Exception as e:
                self.ui_queue.put(lambda: messagebox.showerror("Backup Error", f"Failed to backup database: {e}"))

        self.threaded_task(self.backup_button, _task)


    def restore_database(self):
        if not messagebox.askyesno("Restore Database", "WARNING: Restoring will overwrite your current data and restart the app. Do you want to continue?"):
            return
        
        file_path = filedialog.askopenfilename(
            filetypes=[("Database files", "*.db"), ("All files", "*.*")],
            title="Select Database Backup to Restore"
        )
        if not file_path: 
            return 

        def _task():
            try:
                shutil.copyfile(file_path, 'fitness_data.db')
                self.ui_queue.put(lambda: messagebox.showinfo("Success", "Database restored. The application will now close. Please restart it."))
                self.ui_queue.put(self.destroy) 
            except Exception as e:
                self.ui_queue.put(lambda: messagebox.showerror("Restore Error", f"Failed to restore database: {e}"))
        
        self.threaded_task(self.restore_button, _task)

if __name__ == "__main__":
    init_db()
    app = FitnessTrackerApp()
    app.mainloop()
