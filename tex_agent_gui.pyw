import base64
import json
import requests
import os
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import io
from PIL import Image, ImageTk, ImageDraw
import webbrowser

# 尝试导入OpenCV和NumPy用于PBR生成
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("=" * 60)
    print("⚠️  警告: 未安装 OpenCV 和 NumPy！")
    print("   PBR贴图生成功能将不可用。")
    print("   请安装: pip install opencv-python numpy")
    print("=" * 60)

# ================= 游戏风格配色 =================
COLORS = {
    "bg_dark": "#0d1b3e",
    "bg_card": "#1a3a6e",
    "bg_card_light": "#244a8a",
    "accent_blue": "#4a9eff",
    "accent_cyan": "#00d4ff",
    "accent_yellow": "#ffc107",
    "accent_green": "#4caf50",
    "accent_red": "#f44336",
    "accent_orange": "#ff5722",
    "accent_purple": "#9c27b0",
    "text_white": "#ffffff",
    "text_gray": "#b0c4de",
    "border": "#3a5a9e",
    "tab_active": "#4a9eff",
    "tab_inactive": "#1a3a6e",
}

DEFAULT_CONFIG = {
    "api_key": "",
    "base_url": "https://api.apimart.ai/v1",
    "vision_model": "gemini-2.0-flash-exp",
    "draw_model": "gemini-3.1-flash-image-preview"
}
CONFIG_FILE = "config.json"
GENERATION_HISTORY_FILE = "generation_history.json"
IMPORTED_TEXTURES_FILE = "imported_textures.json"


class TextureAgentApp:
    def __init__(self, root):
        self.root = root
        self.root.title("🎮 AI 材质定向采样 Agent")
        self.root.geometry("1400x900")
        self.root.configure(bg=COLORS["bg_dark"])
        
        # 配置
        self.config = self.load_config()
        
        # 图像相关
        self.original_image = None
        self.display_image = None
        self.tk_image = None
        self.markers = []
        self.scale_factor = 1.0
        self.crop_size = 192
        self.image_path = ""
        
        # 生成历史记录
        self.generation_history = []
        self.imported_textures = []
        self.current_tab = "generate"
        
        # 工作标志
        self.is_working = False
        
        self.create_main_ui()
        
    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return DEFAULT_CONFIG.copy()
    
    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"保存配置失败: {e}")
    
    def load_generation_history(self):
        """加载生成历史"""
        if os.path.exists(GENERATION_HISTORY_FILE):
            try:
                with open(GENERATION_HISTORY_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return []
    
    def save_generation_history(self):
        """保存生成历史"""
        try:
            with open(GENERATION_HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.generation_history, f, indent=4, ensure_ascii=False, default=str)
        except Exception as e:
            print(f"保存历史失败: {e}")
    
    def load_imported_textures(self):
        """加载导入的贴图列表"""
        if os.path.exists(IMPORTED_TEXTURES_FILE):
            try:
                with open(IMPORTED_TEXTURES_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return []
    
    def save_imported_textures(self):
        """保存导入的贴图列表"""
        try:
            with open(IMPORTED_TEXTURES_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.imported_textures, f, indent=4, ensure_ascii=False, default=str)
        except Exception as e:
            print(f"保存导入贴图列表失败: {e}")
    
    def create_main_ui(self):
        """创建主界面"""
        # 顶部标题栏
        title_frame = tk.Frame(self.root, bg=COLORS["bg_dark"], height=70)
        title_frame.pack(fill=tk.X, padx=15, pady=(10, 0))
        title_frame.pack_propagate(False)
        
        tk.Label(title_frame, text="🎨 AI 材质定向采样 Agent", 
                bg=COLORS["bg_dark"], fg=COLORS["accent_cyan"],
                font=("微软雅黑", 22, "bold")).pack(side=tk.LEFT, padx=10)
        
        # 分页栏
        tab_frame = tk.Frame(self.root, bg=COLORS["bg_dark"], height=45)
        tab_frame.pack(fill=tk.X, padx=15, pady=(5, 0))
        tab_frame.pack_propagate(False)
        
        self.tab_generate_btn = tk.Button(tab_frame, text="生成贴图", 
                                         bg=COLORS["tab_active"], fg=COLORS["text_white"],
                                         font=("微软雅黑", 12, "bold"), relief="flat",
                                         padx=25, pady=5, cursor="hand2",
                                         command=lambda: self.switch_tab("generate"))
        self.tab_generate_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.tab_edit_btn = tk.Button(tab_frame, text="编辑贴图", 
                                     bg=COLORS["tab_inactive"], fg=COLORS["text_gray"],
                                     font=("微软雅黑", 12), relief="flat",
                                     padx=25, pady=5, cursor="hand2",
                                     command=lambda: self.switch_tab("edit"))
        self.tab_edit_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.tab_pbr_btn = tk.Button(tab_frame, text="PBR贴图", 
                                    bg=COLORS["tab_inactive"], fg=COLORS["text_gray"],
                                    font=("微软雅黑", 12), relief="flat",
                                    padx=25, pady=5, cursor="hand2",
                                    command=lambda: self.switch_tab("pbr"))
        self.tab_pbr_btn.pack(side=tk.LEFT)
        
        # 内容区域容器
        self.content_frame = tk.Frame(self.root, bg=COLORS["bg_dark"])
        self.content_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        
        # 创建三个分页
        self.generate_frame = tk.Frame(self.content_frame, bg=COLORS["bg_dark"])
        self.edit_frame = tk.Frame(self.content_frame, bg=COLORS["bg_dark"])
        self.pbr_frame = tk.Frame(self.content_frame, bg=COLORS["bg_dark"])
        
        self.create_generate_page()
        self.create_edit_page()
        self.create_pbr_page()
        
        # 默认显示生成页
        self.show_generate_page()
        
    def switch_tab(self, tab_name):
        """切换分页"""
        self.current_tab = tab_name
        # 重置所有按钮样式
        self.tab_generate_btn.config(bg=COLORS["tab_inactive"], fg=COLORS["text_gray"], font=("微软雅黑", 12))
        self.tab_edit_btn.config(bg=COLORS["tab_inactive"], fg=COLORS["text_gray"], font=("微软雅黑", 12))
        self.tab_pbr_btn.config(bg=COLORS["tab_inactive"], fg=COLORS["text_gray"], font=("微软雅黑", 12))
        
        if tab_name == "generate":
            self.tab_generate_btn.config(bg=COLORS["tab_active"], fg=COLORS["text_white"], font=("微软雅黑", 12, "bold"))
            self.show_generate_page()
        elif tab_name == "edit":
            self.tab_edit_btn.config(bg=COLORS["tab_active"], fg=COLORS["text_white"], font=("微软雅黑", 12, "bold"))
            self.show_edit_page()
            self.refresh_edit_page()
        else:  # pbr
            self.tab_pbr_btn.config(bg=COLORS["tab_active"], fg=COLORS["text_white"], font=("微软雅黑", 12, "bold"))
            self.show_pbr_page()
            self.refresh_pbr_page()
    
    def show_generate_page(self):
        """显示生成页"""
        self.edit_frame.pack_forget()
        self.pbr_frame.pack_forget()
        self.generate_frame.pack(fill=tk.BOTH, expand=True)
    
    def show_edit_page(self):
        """显示编辑页"""
        self.generate_frame.pack_forget()
        self.pbr_frame.pack_forget()
        self.edit_frame.pack(fill=tk.BOTH, expand=True)
    
    def show_pbr_page(self):
        """显示PBR页"""
        self.generate_frame.pack_forget()
        self.edit_frame.pack_forget()
        self.pbr_frame.pack(fill=tk.BOTH, expand=True)
    
    def create_generate_page(self):
        """创建生成贴图页"""
        # 主分割面板
        paned = tk.PanedWindow(self.generate_frame, orient=tk.HORIZONTAL, bg=COLORS["border"])
        paned.pack(fill=tk.BOTH, expand=True)
        
        # 左侧控制面板
        left_panel = tk.Frame(paned, bg=COLORS["bg_dark"], width=380)
        paned.add(left_panel, minsize=380)
        
        # 右侧画布面板
        right_panel = tk.Frame(paned, bg=COLORS["bg_card"])
        paned.add(right_panel, minsize=600)
        
        self.create_left_panel(left_panel)
        self.create_canvas_panel(right_panel)
    
    def create_left_panel(self, parent):
        """创建左侧面板"""
        # API 配置卡片
        api_card = tk.Frame(parent, bg=COLORS["bg_card"], padx=12, pady=12,
                           highlightbackground=COLORS["border"], highlightthickness=2)
        api_card.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(api_card, text="⚙️ API 配置", bg=COLORS["bg_card"], 
                fg=COLORS["accent_cyan"], font=("微软雅黑", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        
        self.create_labeled_entry(api_card, "API Key:", "api_key", show="*", value=self.config.get("api_key", ""))
        self.create_labeled_entry(api_card, "API 地址:", "base_url", value=self.config.get("base_url", DEFAULT_CONFIG["base_url"]))
        self.create_labeled_entry(api_card, "视觉模型:", "vision_model", value=self.config.get("vision_model", DEFAULT_CONFIG["vision_model"]))
        self.create_labeled_entry(api_card, "生图模型:", "draw_model", value=self.config.get("draw_model", DEFAULT_CONFIG["draw_model"]))
        
        btn_frame = tk.Frame(api_card, bg=COLORS["bg_card"])
        btn_frame.pack(fill=tk.X, pady=(8, 0))
        
        tk.Button(btn_frame, text="💾 保存", bg=COLORS["accent_blue"], fg=COLORS["text_white"],
                 font=("微软雅黑", 9, "bold"), relief="raised", bd=2,
                 command=self.save_config_from_ui).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="🔌 测试", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                 font=("微软雅黑", 9, "bold"), relief="raised", bd=2,
                 command=self.test_connection).pack(side=tk.LEFT, padx=2)
        
        # 操作卡片
        op_card = tk.Frame(parent, bg=COLORS["bg_card"], padx=12, pady=12,
                          highlightbackground=COLORS["border"], highlightthickness=2)
        op_card.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(op_card, text="🎮 操作", bg=COLORS["bg_card"], 
                fg=COLORS["accent_cyan"], font=("微软雅黑", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        
        tk.Button(op_card, text="📁 导入概念图", bg=COLORS["accent_yellow"], fg=COLORS["bg_dark"],
                 font=("微软雅黑", 11, "bold"), relief="raised", bd=2, padx=10, pady=5,
                 activebackground="#ffdb4d", cursor="hand2",
                 command=self.load_image).pack(fill=tk.X, pady=3)
        
        # 采样大小
        size_frame = tk.Frame(op_card, bg=COLORS["bg_card"])
        size_frame.pack(fill=tk.X, pady=5)
        tk.Label(size_frame, text="采样大小:", bg=COLORS["bg_card"], fg=COLORS["text_white"]).pack(side=tk.LEFT)
        self.crop_size_var = tk.StringVar(value="192")
        tk.OptionMenu(size_frame, self.crop_size_var, "128", "192", "256", "512").pack(side=tk.LEFT, padx=5)
        tk.Label(size_frame, text="💡 小=少透视畸变", bg=COLORS["bg_card"], 
                fg=COLORS["text_gray"], font=("微软雅黑", 8)).pack(side=tk.LEFT)
        
        # 标记列表
        tk.Label(op_card, text="📍 标记列表:", bg=COLORS["bg_card"], 
                fg=COLORS["text_white"], font=("微软雅黑", 10, "bold")).pack(anchor=tk.W, pady=(10, 5))
        
        list_frame = tk.Frame(op_card, bg=COLORS["bg_card"])
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.marker_listbox = tk.Listbox(list_frame, bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                         selectbackground=COLORS["accent_blue"], height=6)
        self.marker_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = tk.Scrollbar(list_frame, command=self.marker_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.marker_listbox.config(yscrollcommand=scrollbar.set)
        
        list_btn_frame = tk.Frame(op_card, bg=COLORS["bg_card"])
        list_btn_frame.pack(fill=tk.X, pady=5)
        
        tk.Button(list_btn_frame, text="🗑️ 删除选中", bg=COLORS["accent_red"], fg=COLORS["text_white"],
                 font=("微软雅黑", 9), relief="raised", bd=2,
                 command=self.delete_selected_marker).pack(side=tk.LEFT, padx=2)
        tk.Button(list_btn_frame, text="🗑️ 清空全部", bg="#c62828", fg=COLORS["text_white"],
                 font=("微软雅黑", 9), relief="raised", bd=2,
                 command=self.clear_all_markers).pack(side=tk.LEFT, padx=2)
        
        tk.Button(op_card, text="🚀 一键生成标记贴图", bg=COLORS["accent_orange"], fg=COLORS["text_white"],
                 font=("微软雅黑", 13, "bold"), relief="raised", bd=3, padx=10, pady=8,
                 activebackground="#ff7043", cursor="hand2",
                 command=self.start_generation).pack(fill=tk.X, pady=(10, 5))
        
        # 状态日志
        log_card = tk.Frame(parent, bg=COLORS["bg_card"], padx=10, pady=10,
                           highlightbackground=COLORS["border"], highlightthickness=2)
        log_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        tk.Label(log_card, text="📋 状态日志", bg=COLORS["bg_card"], 
                fg=COLORS["accent_cyan"], font=("微软雅黑", 11, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        self.status_text = scrolledtext.ScrolledText(log_card, wrap=tk.WORD, height=10,
                                                      bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                                      font=("Consolas", 9), relief="sunken", bd=2)
        self.status_text.pack(fill=tk.BOTH, expand=True)
        self.status_text.config(state=tk.DISABLED)
        
        self.status_text.tag_configure("error", foreground=COLORS["accent_red"])
        self.status_text.tag_configure("success", foreground=COLORS["accent_green"])
        self.status_text.tag_configure("info", foreground=COLORS["accent_cyan"])
        self.status_text.tag_configure("warning", foreground=COLORS["accent_yellow"])
        
        # 进度条
        self.progress = ttk.Progressbar(parent, mode='indeterminate')
        self.progress.pack(fill=tk.X, pady=(0, 5))
    
    def create_canvas_panel(self, parent):
        """创建画布面板"""
        header = tk.Frame(parent, bg=COLORS["bg_card"], height=40)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        self.canvas_label = tk.Label(header, text="🖼️ 请先导入概念图", 
                                    bg=COLORS["bg_card"], fg=COLORS["text_white"],
                                    font=("微软雅黑", 11, "bold"))
        self.canvas_label.pack(side=tk.LEFT, padx=15, pady=5)
        
        self.canvas_info = tk.Label(header, text="", 
                                   bg=COLORS["bg_card"], fg=COLORS["text_gray"],
                                   font=("微软雅黑", 9))
        self.canvas_info.pack(side=tk.RIGHT, padx=15, pady=5)
        
        canvas_frame = tk.Frame(parent, bg=COLORS["bg_dark"], padx=5, pady=5)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        
        self.canvas = tk.Canvas(canvas_frame, bg="#2a2a2a", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<Configure>", self.on_canvas_resize)
        
        self.hint_label = tk.Label(canvas_frame, text="💡 点击「导入概念图」开始，然后在图片上点击需要采样的材质位置",
                                  bg=COLORS["bg_dark"], fg=COLORS["text_gray"],
                                  font=("微软雅黑", 10))
        self.hint_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
    
    def create_edit_page(self):
        """创建编辑贴图页"""
        # 顶部工具栏
        toolbar = tk.Frame(self.edit_frame, bg=COLORS["bg_card"], height=50)
        toolbar.pack(fill=tk.X, pady=(0, 10))
        toolbar.pack_propagate(False)
        
        tk.Label(toolbar, text="📝 编辑已生成的贴图", bg=COLORS["bg_card"], 
                fg=COLORS["accent_cyan"], font=("微软雅黑", 14, "bold")).pack(side=tk.LEFT, padx=15, pady=5)
        
        tk.Button(toolbar, text="📁 导入贴图编辑", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                 font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                 activebackground="#66bb6a", cursor="hand2",
                 command=self.show_import_texture_dialog).pack(side=tk.LEFT, padx=15, pady=5)
        
        tk.Button(toolbar, text="🔄 刷新列表", bg=COLORS["accent_blue"], fg=COLORS["text_white"],
                 font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                 command=self.refresh_edit_page).pack(side=tk.RIGHT, padx=15, pady=5)
        
        # 主内容区 - 上下分割
        content_paned = tk.PanedWindow(self.edit_frame, orient=tk.VERTICAL, bg=COLORS["border"])
        content_paned.pack(fill=tk.BOTH, expand=True)
        
        # 上部：贴图列表区
        list_frame = tk.Frame(content_paned, bg=COLORS["bg_dark"])
        content_paned.add(list_frame, height=500)
        
        # 创建可滚动区域
        canvas_container = tk.Frame(list_frame, bg=COLORS["bg_dark"])
        canvas_container.pack(fill=tk.BOTH, expand=True)
        
        self.edit_canvas = tk.Canvas(canvas_container, bg=COLORS["bg_dark"], highlightthickness=0)
        scrollbar = tk.Scrollbar(canvas_container, orient="vertical", command=self.edit_canvas.yview)
        
        self.edit_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.edit_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 贴图列表容器
        self.texture_list_frame = tk.Frame(self.edit_canvas, bg=COLORS["bg_dark"], padx=10, pady=10)
        self.edit_canvas.create_window((0, 0), window=self.texture_list_frame, anchor="nw", width=1350)
        
        self.texture_list_frame.bind("<Configure>", 
            lambda e: self.edit_canvas.configure(scrollregion=self.edit_canvas.bbox("all")))
        
        # 下部：状态日志和进度区
        status_frame = tk.Frame(content_paned, bg=COLORS["bg_card"], padx=10, pady=10,
                               highlightbackground=COLORS["border"], highlightthickness=2)
        content_paned.add(status_frame, height=200)
        
        tk.Label(status_frame, text="📋 重新生成状态", bg=COLORS["bg_card"], 
                fg=COLORS["accent_cyan"], font=("微软雅黑", 11, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        # 状态文本框
        self.edit_status_text = scrolledtext.ScrolledText(status_frame, wrap=tk.WORD, height=6,
                                                          bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                                          font=("Consolas", 9), relief="sunken", bd=2)
        self.edit_status_text.pack(fill=tk.BOTH, expand=True)
        self.edit_status_text.config(state=tk.DISABLED)
        
        # 配置标签样式
        self.edit_status_text.tag_configure("error", foreground=COLORS["accent_red"])
        self.edit_status_text.tag_configure("success", foreground=COLORS["accent_green"])
        self.edit_status_text.tag_configure("info", foreground=COLORS["accent_cyan"])
        self.edit_status_text.tag_configure("warning", foreground=COLORS["accent_yellow"])
        
        # 进度条
        self.edit_progress = ttk.Progressbar(status_frame, mode='indeterminate')
        self.edit_progress.pack(fill=tk.X, pady=(5, 0))
    
    def create_pbr_page(self):
        """创建PBR贴图页"""
        # 顶部工具栏
        toolbar = tk.Frame(self.pbr_frame, bg=COLORS["bg_card"], height=50)
        toolbar.pack(fill=tk.X, pady=(0, 10))
        toolbar.pack_propagate(False)
        
        tk.Label(toolbar, text="🔮 PBR贴图生成", bg=COLORS["bg_card"], 
                fg=COLORS["accent_purple"], font=("微软雅黑", 14, "bold")).pack(side=tk.LEFT, padx=15, pady=5)
        
        if not CV2_AVAILABLE:
            tk.Label(toolbar, text="⚠️ OpenCV未安装，PBR功能不可用", bg=COLORS["bg_card"], 
                    fg=COLORS["accent_red"], font=("微软雅黑", 10)).pack(side=tk.LEFT, padx=20)
        
        tk.Button(toolbar, text="📁 导入颜色贴图", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                 font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                 activebackground="#66bb6a", cursor="hand2",
                 command=self.import_custom_texture).pack(side=tk.LEFT, padx=15, pady=5)
        
        tk.Button(toolbar, text="🔄 刷新列表", bg=COLORS["accent_blue"], fg=COLORS["text_white"],
                 font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                 command=self.refresh_pbr_page).pack(side=tk.RIGHT, padx=15, pady=5)
        
        # 主内容区 - 上下分割
        content_paned = tk.PanedWindow(self.pbr_frame, orient=tk.VERTICAL, bg=COLORS["border"])
        content_paned.pack(fill=tk.BOTH, expand=True)
        
        # 上部：PBR贴图列表区
        list_frame = tk.Frame(content_paned, bg=COLORS["bg_dark"])
        content_paned.add(list_frame, height=500)
        
        # 创建可滚动区域
        canvas_container = tk.Frame(list_frame, bg=COLORS["bg_dark"])
        canvas_container.pack(fill=tk.BOTH, expand=True)
        
        self.pbr_canvas = tk.Canvas(canvas_container, bg=COLORS["bg_dark"], highlightthickness=0)
        scrollbar = tk.Scrollbar(canvas_container, orient="vertical", command=self.pbr_canvas.yview)
        
        self.pbr_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.pbr_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # PBR贴图列表容器
        self.pbr_list_frame = tk.Frame(self.pbr_canvas, bg=COLORS["bg_dark"], padx=10, pady=10)
        self.pbr_canvas.create_window((0, 0), window=self.pbr_list_frame, anchor="nw", width=1350)
        
        self.pbr_list_frame.bind("<Configure>", 
            lambda e: self.pbr_canvas.configure(scrollregion=self.pbr_canvas.bbox("all")))
        
        # 下部：状态日志和进度区
        status_frame = tk.Frame(content_paned, bg=COLORS["bg_card"], padx=10, pady=10,
                               highlightbackground=COLORS["border"], highlightthickness=2)
        content_paned.add(status_frame, height=200)
        
        tk.Label(status_frame, text="📋 PBR生成状态", bg=COLORS["bg_card"], 
                fg=COLORS["accent_purple"], font=("微软雅黑", 11, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        # 状态文本框
        self.pbr_status_text = scrolledtext.ScrolledText(status_frame, wrap=tk.WORD, height=6,
                                                          bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                                          font=("Consolas", 9), relief="sunken", bd=2)
        self.pbr_status_text.pack(fill=tk.BOTH, expand=True)
        self.pbr_status_text.config(state=tk.DISABLED)
        
        # 配置标签样式
        self.pbr_status_text.tag_configure("error", foreground=COLORS["accent_red"])
        self.pbr_status_text.tag_configure("success", foreground=COLORS["accent_green"])
        self.pbr_status_text.tag_configure("info", foreground=COLORS["accent_cyan"])
        self.pbr_status_text.tag_configure("warning", foreground=COLORS["accent_yellow"])
        
        # 进度条
        self.pbr_progress = ttk.Progressbar(status_frame, mode='indeterminate')
        self.pbr_progress.pack(fill=tk.X, pady=(5, 0))


# ===================== 以下为保留的功能方法 =====================

    def create_labeled_entry(self, parent, label, attr, show=None, value=""):
        """创建带标签的输入框"""
        frame = tk.Frame(parent, bg=COLORS["bg_card"])
        frame.pack(fill=tk.X, pady=3)
        
        tk.Label(frame, text=label, bg=COLORS["bg_card"], fg=COLORS["text_gray"],
                font=("微软雅黑", 9), width=10, anchor=tk.E).pack(side=tk.LEFT)
        
        entry = tk.Entry(frame, show=show if show else "", font=("微软雅黑", 9),
                        bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                        insertbackground=COLORS["text_white"], relief="sunken", bd=2)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        entry.insert(0, value)
        setattr(self, f"{attr}_entry", entry)
    
    def log(self, message, tag=None):
        """添加日志"""
        self.status_text.config(state=tk.NORMAL)
        self.status_text.insert(tk.END, f"{message}\n", tag)
        self.status_text.see(tk.END)
        self.status_text.config(state=tk.DISABLED)
        self.root.update_idletasks()
    
    def log_edit(self, message, tag=None):
        """在编辑页添加日志"""
        self.edit_status_text.config(state=tk.NORMAL)
        self.edit_status_text.insert(tk.END, f"{message}\n", tag)
        self.edit_status_text.see(tk.END)
        self.edit_status_text.config(state=tk.DISABLED)
        self.root.update_idletasks()
    
    def log_pbr(self, message, tag=None):
        """在PBR页添加日志"""
        self.pbr_status_text.config(state=tk.NORMAL)
        self.pbr_status_text.insert(tk.END, f"{message}\n", tag)
        self.pbr_status_text.see(tk.END)
        self.pbr_status_text.config(state=tk.DISABLED)
        self.root.update_idletasks()
    
    def save_config_from_ui(self):
        """从UI保存配置"""
        self.config["api_key"] = self.api_key_entry.get().strip()
        self.config["base_url"] = self.base_url_entry.get().strip()
        self.config["vision_model"] = self.vision_model_entry.get().strip()
        self.config["draw_model"] = self.draw_model_entry.get().strip()
        self.save_config()
        self.log("✅ 配置已保存", "success")
        messagebox.showinfo("成功", "配置已保存！")
    
    def test_connection(self):
        """测试连接"""
        api_key = self.api_key_entry.get().strip()
        base_url = self.base_url_entry.get().strip()
        vision_model = self.vision_model_entry.get().strip()
        
        if not api_key:
            messagebox.showerror("错误", "请输入 API Key！")
            return
        
        self.log(f"🔌 测试连接: {vision_model}...", "info")
        
        def do_test():
            try:
                chat_url = f"{base_url}/chat/completions"
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                payload = {
                    "model": vision_model,
                    "messages": [{"role": "user", "content": "Say OK"}],
                    "max_tokens": 5,
                    "stream": False
                }
                resp = requests.post(chat_url, headers=headers, json=payload, timeout=30).json()
                if 'choices' in resp:
                    self.root.after(0, lambda: self.log("✅ 连接成功！", "success"))
                    self.root.after(0, lambda: messagebox.showinfo("成功", "API 连接正常！"))
                else:
                    error = resp.get('error', {}).get('message', '未知错误')
                    self.root.after(0, lambda: self.log(f"❌ 连接失败: {error}", "error"))
            except Exception as e:
                self.root.after(0, lambda: self.log(f"❌ 错误: {e}", "error"))
        
        threading.Thread(target=do_test, daemon=True).start()
    
    def load_image(self):
        """导入图片"""
        file_path = filedialog.askopenfilename(
            title="选择场景概念图",
            filetypes=[("图片文件", "*.png;*.jpg;*.jpeg;*.bmp")]
        )
        if not file_path:
            return
        
        try:
            self.original_image = Image.open(file_path).convert("RGB")
            self.image_path = file_path
            self.markers = []
            self.update_marker_listbox()
            
            self.canvas_label.config(text=f"🖼️ {os.path.basename(file_path)}")
            self.canvas_info.config(text=f"{self.original_image.size[0]}x{self.original_image.size[1]}")
            
            self.hint_label.place_forget()
            self.log(f"✅ 导入图片: {file_path}", "success")
            self.log(f"   尺寸: {self.original_image.size[0]}x{self.original_image.size[1]}", "info")
            
            self.update_canvas()
        except Exception as e:
            messagebox.showerror("错误", f"无法加载图片: {e}")
    
    def on_canvas_resize(self, event=None):
        if self.original_image:
            self.update_canvas()
    
    def update_canvas(self):
        """更新画布"""
        if not self.original_image:
            return
        
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width < 50 or canvas_height < 50:
            self.root.after(100, self.update_canvas)
            return
        
        img_w, img_h = self.original_image.size
        scale_w = canvas_width / img_w
        scale_h = canvas_height / img_h
        self.scale_factor = min(scale_w, scale_h, 1.0)
        
        new_w = int(img_w * self.scale_factor)
        new_h = int(img_h * self.scale_factor)
        
        self.display_image = self.original_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(self.display_image)
        
        self.canvas.delete("all")
        
        x_offset = (canvas_width - new_w) // 2
        y_offset = (canvas_height - new_h) // 2
        self.canvas.create_image(x_offset, y_offset, anchor=tk.NW, image=self.tk_image)
        
        self.redraw_markers(x_offset, y_offset)
    
    def on_canvas_click(self, event):
        """处理画布点击"""
        if not self.original_image:
            messagebox.showwarning("提示", "请先导入概念图！")
            return
        
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        new_w = int(self.original_image.width * self.scale_factor)
        new_h = int(self.original_image.height * self.scale_factor)
        x_offset = (canvas_width - new_w) // 2
        y_offset = (canvas_height - new_h) // 2
        
        if not (x_offset <= event.x <= x_offset + new_w and y_offset <= event.y <= y_offset + new_h):
            return
        
        orig_x = int((event.x - x_offset) / self.scale_factor)
        orig_y = int((event.y - y_offset) / self.scale_factor)
        
        orig_x = max(0, min(orig_x, self.original_image.width - 1))
        orig_y = max(0, min(orig_y, self.original_image.height - 1))
        
        marker_id = len(self.markers) + 1
        self.markers.append((orig_x, orig_y, f"标记{marker_id}"))
        
        self.log(f"📍 添加标记 #{marker_id}: 原图坐标 ({orig_x}, {orig_y})", "info")
        
        self.update_marker_listbox()
        self.redraw_markers(x_offset, y_offset)
    
    def redraw_markers(self, x_offset=0, y_offset=0):
        """重绘标记"""
        self.canvas.delete("marker")
        
        for i, (ox, oy, name) in enumerate(self.markers):
            cx = int(ox * self.scale_factor) + x_offset
            cy = int(oy * self.scale_factor) + y_offset
            
            r = 12
            self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r, 
                                   outline=COLORS["accent_red"], width=3, tags="marker")
            
            self.canvas.create_rectangle(cx-8, cy-r-18, cx+8, cy-r-2,
                                        fill=COLORS["accent_red"], outline="", tags="marker")
            self.canvas.create_text(cx, cy-r-10, text=str(i + 1), fill=COLORS["text_white"],
                                   font=("微软雅黑", 9, "bold"), tags="marker")
    
    def update_marker_listbox(self):
        """更新标记列表"""
        self.marker_listbox.delete(0, tk.END)
        for i, (x, y, name) in enumerate(self.markers):
            self.marker_listbox.insert(tk.END, f"#{i+1}: ({x}, {y})")
    
    def delete_selected_marker(self):
        """删除选中标记"""
        selection = self.marker_listbox.curselection()
        if not selection:
            messagebox.showwarning("提示", "请先在列表中选择一个标记")
            return
        
        idx = selection[0]
        if 0 <= idx < len(self.markers):
            del self.markers[idx]
            self.markers = [(x, y, f"标记{i+1}") for i, (x, y, _) in enumerate(self.markers)]
            self.update_marker_listbox()
            self.update_canvas()
            self.log(f"🗑️ 删除标记 #{idx+1}", "warning")
    
    def clear_all_markers(self):
        """清空所有标记"""
        if not self.markers:
            return
        if messagebox.askyesno("确认", "确定要清空所有标记吗？"):
            self.markers = []
            self.update_marker_listbox()
            self.update_canvas()
            self.log("🗑️ 清空所有标记", "warning")
    
    def encode_image_base64(self, img):
        """PIL图像转Base64"""
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=90)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    def start_generation(self):
        """开始生成"""
        if not self.original_image or not self.markers:
            messagebox.showwarning("提示", "请先导入图片并添加至少一个标记！")
            return
        
        api_key = self.api_key_entry.get().strip()
        if not api_key:
            messagebox.showerror("错误", "请输入 API Key！")
            return
        
        if self.is_working:
            return
        
        self.is_working = True
        self.progress.start()
        
        thread = threading.Thread(target=self.run_generation_pipeline, args=(api_key,), daemon=True)
        thread.start()
    
    def run_generation_pipeline(self, api_key):
        """生成流水线"""
        try:
            base_url = self.base_url_entry.get().strip()
            vision_model = self.vision_model_entry.get().strip()
            draw_model = self.draw_model_entry.get().strip()
            crop_size = int(self.crop_size_var.get())
            
            chat_url = f"{base_url}/chat/completions"
            submit_url = f"{base_url}/images/generations"
            task_url = f"{base_url}/tasks"
            output_dir = "./output_textures"
            os.makedirs(output_dir, exist_ok=True)
            
            self.root.after(0, lambda: self.log(f"\n🚀 开始生成 {len(self.markers)} 个材质贴图...", "info"))
            
            # 保存概念图
            concept_path = os.path.join(output_dir, f"concept_{int(time.time())}.jpg")
            self.original_image.save(concept_path, "JPEG", quality=90)
            
            full_base64 = self.encode_image_base64(self.original_image)
            
            for i, (cx, cy, name) in enumerate(self.markers):
                self.root.after(0, lambda idx=i+1, total=len(self.markers): 
                    self.log(f"\n{'='*50}", "info"))
                self.root.after(0, lambda idx=i+1, x=cx, y=cy: 
                    self.log(f"📍 处理标记 #{idx}: 坐标 ({x}, {y})", "info"))
                
                # 裁剪采样图
                half = crop_size // 2
                left = max(0, cx - half)
                top = max(0, cy - half)
                right = min(self.original_image.width, cx + half)
                bottom = min(self.original_image.height, cy + half)
                
                crop_img = self.original_image.crop((left, top, right, bottom))
                crop_base64 = self.encode_image_base64(crop_img)
                
                # 保存采样图
                crop_path = os.path.join(output_dir, f"crop_{i+1}_{int(time.time())}.jpg")
                crop_img.save(crop_path, "JPEG", quality=90)
                
                self.root.after(0, lambda s=crop_img.size: 
                    self.log(f"   ✂️ 采样区域: {s[0]}x{s[1]}", "info"))
                
                # AI分析
                self.root.after(0, lambda: self.log("   🧠 AI分析材质中...", "info"))
                prompt, mat_name = self.analyze_material(api_key, chat_url, vision_model, full_base64, crop_base64)
                
                if not prompt:
                    self.root.after(0, lambda: self.log("   ❌ 分析失败，跳过", "error"))
                    continue
                
                self.root.after(0, lambda n=mat_name: self.log(f"   ✅ 识别材质: {n}", "success"))
                
                # 生成贴图
                self.root.after(0, lambda: self.log("   🎨 生成贴图中...", "info"))
                success = self.generate_single_texture(api_key, submit_url, task_url, draw_model, 
                                                       prompt, mat_name, crop_base64, i+1, output_dir)
                
                if success:
                    self.root.after(0, lambda: self.log("   ✅ 生成完成", "success"))
                else:
                    self.root.after(0, lambda: self.log("   ❌ 生成失败", "error"))
                
                # 保存到历史记录
                if success:
                    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    save_name = f"Mark{i+1}_{mat_name}.png"
                    save_path = os.path.join(output_dir, save_name)
                    
                    record = {
                        "material_name": mat_name,
                        "prompt": prompt,
                        "output_path": save_path,
                        "timestamp": timestamp,
                        "crop_image_base64": crop_base64,
                        "crop_image_path": crop_path,
                        "crop_size": crop_size,
                        "concept_image_path": concept_path,
                        "marker_index": i+1,
                        "marker_coord": (cx, cy)
                    }
                    self.generation_history.append(record)
                    self.save_generation_history()
                
                time.sleep(1)
            
            self.root.after(0, lambda: self.log(f"\n{'='*50}", "info"))
            self.root.after(0, lambda: self.log("🎉 全部生成完成！", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", 
                f"全部 {len(self.markers)} 个贴图生成完毕！\n\n可在「编辑贴图」和「PBR贴图」页面查看"))
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"发生错误:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.progress.stop())
    
    def analyze_material(self, api_key, chat_url, vision_model, full_b64, crop_b64):
        """分析材质"""
        try:
            system_prompt = """你是3D游戏材质师。我给你两张图：
图1是完整概念图（参考整体画风、色调、渲染风格）。
图2是局部采样图（需要识别的具体材质）。

请识别图2的物理材质，并写一句用于AI生图的高清英文提示词。

【极其重要的生图规则】：
1. 强制特写镜头：CLOSE-UP MACRO VIEW, zoomed in（确保细节撑满画布，不是远处小图案）
2. 单一连续表面：single continuous texture surface（整张图是一个完整材质，不要内部分块）
3. 强制无缝与二维展开：SEAMLESS edges only, strict orthographic top-down view, completely flat 2D surface
4. 彻底抹除透视：NO perspective, NO depth, NO horizon line, NO walls, NO foreshortening
5. 显存优化禁令：NO internal repetition, NO pre-tiled grid patterns inside the image, NO miniature repeating elements（禁止内部重复，禁止预平铺，禁止微小重复元素）
6. 格式规范：ONLY single full-canvas diffuse color map, 严禁使用 "PBR material set"
7. 禁止元素：NO grids, NO split screens, NO multiple maps, NO text labels, NO watermarks
8. 强制要求画风和色调匹配原画

输出JSON格式：{"material_name": "简短英文名(如cobblestone_ground)", "prompt": "详细英文提示词"}"""
            
            payload = {
                "model": vision_model,
                "response_format": {"type": "json_object"},
                "stream": False,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": [
                        {"type": "text", "text": "图1:完整场景概念图（参考画风）"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{full_b64}"}},
                        {"type": "text", "text": "图2:局部材质采样（请分析这个材质）"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{crop_b64}"}}
                    ]}
                ]
            }
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            resp = requests.post(chat_url, headers=headers, json=payload, timeout=120).json()
            
            result = json.loads(resp['choices'][0]['message']['content'])
            return result.get('prompt', ''), result.get('material_name', f'material_{int(time.time())}')
        except Exception as e:
            print(f"分析错误: {e}")
            return "seamless texture, top-down view, game asset", f"texture_{int(time.time())}"
    
    def generate_single_texture(self, api_key, submit_url, task_url, draw_model, prompt, mat_name, crop_b64, index, output_dir):
        """生成单个贴图"""
        try:
            force_prefix = "CRITICAL: You MUST strictly follow the art style, color palette, lighting, and texture details of the provided reference image. "
            safe_suffix = ", SEAMLESS, TILEABLE texture pattern, perfectly repeating edges, infinite tiling without visible seams, STRICTLY ORTHOGRAPHIC top-down projection, completely FLAT 2D surface, uniform texture scale, NO perspective, NO foreshortening, NO horizon, NO vanishing points, NO walls, NO sky, ONLY single full-canvas diffuse color map, NO grids, filling the entire image evenly"
            full_prompt = force_prefix + prompt + safe_suffix
            
            payload = {
                "model": draw_model,
                "prompt": full_prompt,
                "size": "1:1",
                "n": 1,
                "image_urls": [f"data:image/jpeg;base64,{crop_b64}"]
            }
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            
            max_retries = 3
            for retry in range(max_retries):
                try:
                    submit_resp = requests.post(submit_url, headers=headers, json=payload, timeout=120).json()
                    break
                except (requests.exceptions.Timeout, requests.exceptions.ProxyError):
                    if retry < max_retries - 1:
                        time.sleep(2)
                    else:
                        raise
            
            if submit_resp.get("code") != 200:
                print(f"提交失败: {submit_resp}")
                return False
            
            task_id = submit_resp["data"][0]["task_id"]
            
            max_wait = 60
            waited = 0
            while waited < max_wait:
                task_resp = requests.get(f"{task_url}/{task_id}", headers=headers, timeout=30).json()
                
                if task_resp.get("code") == 200:
                    status = task_resp["data"]["status"]
                    
                    if status == "completed":
                        img_url = task_resp["data"]["result"]["images"][0]["url"][0]
                        img_data = requests.get(img_url, timeout=60).content
                        
                        save_path = os.path.join(output_dir, f"Mark{index}_{mat_name}.png")
                        with open(save_path, 'wb') as f:
                            f.write(img_data)
                        return True
                    elif status in ["failed", "cancelled"]:
                        return False
                
                time.sleep(3)
                waited += 1
            
            return False
        except Exception as e:
            print(f"生成错误: {e}")
            return False


# ===================== 编辑页和PBR页功能方法 =====================

    def show_import_texture_dialog(self):
        """显示导入贴图对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("📁 导入贴图编辑")
        dialog.geometry("500x400")
        dialog.configure(bg=COLORS["bg_card"])
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="导入自定义贴图进行编辑", 
                bg=COLORS["bg_card"], fg=COLORS["accent_cyan"],
                font=("微软雅黑", 14, "bold")).pack(pady=15)
        
        file_frame = tk.Frame(dialog, bg=COLORS["bg_card"])
        file_frame.pack(fill=tk.X, padx=20, pady=10)
        
        tk.Label(file_frame, text="贴图文件:", 
                bg=COLORS["bg_card"], fg=COLORS["text_white"],
                font=("微软雅黑", 10)).pack(side=tk.LEFT)
        
        file_path_var = tk.StringVar()
        file_entry = tk.Entry(file_frame, textvariable=file_path_var, 
                             bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                             font=("微软雅黑", 9), width=30)
        file_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        def browse_file():
            file_path = filedialog.askopenfilename(
                title="选择贴图文件",
                filetypes=[("图片文件", "*.png;*.jpg;*.jpeg;*.bmp;*.tga")]
            )
            if file_path:
                file_path_var.set(file_path)
                base_name = os.path.splitext(os.path.basename(file_path))[0]
                name_entry.delete(0, tk.END)
                name_entry.insert(0, base_name)
        
        tk.Button(file_frame, text="浏览...", bg=COLORS["accent_blue"], fg=COLORS["text_white"],
                 font=("微软雅黑", 9), relief="raised", bd=2,
                 command=browse_file).pack(side=tk.LEFT, padx=5)
        
        name_frame = tk.Frame(dialog, bg=COLORS["bg_card"])
        name_frame.pack(fill=tk.X, padx=20, pady=10)
        
        tk.Label(name_frame, text="材质名称:", 
                bg=COLORS["bg_card"], fg=COLORS["text_white"],
                font=("微软雅黑", 10)).pack(side=tk.LEFT)
        
        name_entry = tk.Entry(name_frame, bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                             font=("微软雅黑", 9), width=35)
        name_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        tk.Label(dialog, text="提示词（用于风格转换，可空）:", 
                bg=COLORS["bg_card"], fg=COLORS["text_white"],
                font=("微软雅黑", 10, "bold")).pack(anchor=tk.W, padx=20, pady=(15, 5))
        
        prompt_text = scrolledtext.ScrolledText(dialog, wrap=tk.WORD, height=6,
                                                bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                                font=("微软雅黑", 9), relief="sunken", bd=2)
        prompt_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)
        prompt_text.insert(tk.END, "seamless texture, top-down view, game asset")
        
        tk.Label(dialog, text="💡 导入后可使用AI修复接缝或风格转换", 
                bg=COLORS["bg_card"], fg=COLORS["text_gray"],
                font=("微软雅黑", 9)).pack(pady=5)
        
        btn_frame = tk.Frame(dialog, bg=COLORS["bg_card"])
        btn_frame.pack(pady=15)
        
        def do_import():
            file_path = file_path_var.get().strip()
            mat_name = name_entry.get().strip()
            prompt = prompt_text.get(1.0, tk.END).strip()
            
            if not file_path:
                messagebox.showwarning("提示", "请选择贴图文件！")
                return
            if not os.path.exists(file_path):
                messagebox.showwarning("提示", "贴图文件不存在！")
                return
            if not mat_name:
                messagebox.showwarning("提示", "请输入材质名称！")
                return
            
            dialog.destroy()
            self.import_texture_for_edit(file_path, mat_name, prompt)
        
        tk.Button(btn_frame, text="✅ 导入", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                 font=("微软雅黑", 11, "bold"), relief="raised", bd=2,
                 command=do_import).pack(side=tk.LEFT, padx=10)
        
        tk.Button(btn_frame, text="❌ 取消", bg=COLORS["accent_red"], fg=COLORS["text_white"],
                 font=("微软雅黑", 11), relief="raised", bd=2,
                 command=dialog.destroy).pack(side=tk.LEFT, padx=10)
        
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() - dialog.winfo_width()) // 2
        y = (dialog.winfo_screenheight() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")

    def import_texture_for_edit(self, file_path, mat_name, prompt):
        """导入贴图到编辑列表"""
        try:
            img = Image.open(file_path).convert("RGB")
            output_dir = "./output_textures"
            os.makedirs(output_dir, exist_ok=True)
            
            timestamp = int(time.time())
            save_name = f"EditImport_{mat_name}_{timestamp}.png"
            save_path = os.path.join(output_dir, save_name)
            
            img.save(save_path, "PNG")
            
            with open(save_path, "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            record = {
                "material_name": mat_name,
                "prompt": prompt,
                "output_path": save_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "crop_image_base64": img_base64,
                "crop_size": min(img.size),
                "is_imported_for_edit": True
            }
            
            self.generation_history.append(record)
            self.save_generation_history()
            
            self.log_edit(f"✅ 导入贴图成功: {mat_name}", "success")
            self.refresh_edit_page()
            
            messagebox.showinfo("成功", f"导入成功！\n\n贴图: {mat_name}\n尺寸: {img.size[0]}x{img.size[1]}")
            
        except Exception as e:
            messagebox.showerror("错误", f"导入失败: {e}")

    def refresh_edit_page(self):
        """刷新编辑页面"""
        for widget in self.texture_list_frame.winfo_children():
            widget.destroy()
        
        self.generation_history = self.load_generation_history()
        
        if not self.generation_history:
            tk.Label(self.texture_list_frame, text="暂无贴图\n\n请先在「生成贴图」页面创建AI贴图\n或点击「📁 导入贴图编辑」按钮导入自己的贴图", 
                    bg=COLORS["bg_dark"], fg=COLORS["text_gray"],
                    font=("微软雅黑", 14), justify=tk.CENTER).pack(pady=100)
            return
        
        for idx, record in enumerate(self.generation_history):
            self.create_texture_edit_card(idx, record)

    def create_texture_edit_card(self, idx, record):
        """创建贴图编辑卡片"""
        card = tk.Frame(self.texture_list_frame, bg=COLORS["bg_card"], padx=15, pady=15,
                       highlightbackground=COLORS["border"], highlightthickness=2)
        card.pack(fill=tk.X, pady=5)
        
        header = tk.Frame(card, bg=COLORS["bg_card"])
        header.pack(fill=tk.X, pady=(0, 10))
        
        is_imported = record.get('is_imported_for_edit', False)
        source_tag = "📁 导入" if is_imported else "🤖 生成"
        source_color = COLORS["accent_green"] if is_imported else COLORS["accent_cyan"]
        
        tk.Label(header, text=f"#{idx+1}: {record.get('material_name', 'Unknown')}", 
                bg=COLORS["bg_card"], fg=source_color,
                font=("微软雅黑", 12, "bold")).pack(side=tk.LEFT)
        
        tk.Label(header, text=source_tag, 
                bg=COLORS["bg_card"], fg=source_color,
                font=("微软雅黑", 9)).pack(side=tk.LEFT, padx=10)
        
        time_str = record.get('timestamp', '未知时间')
        tk.Label(header, text=f"生成时间: {time_str}", 
                bg=COLORS["bg_card"], fg=COLORS["text_gray"],
                font=("微软雅黑", 9)).pack(side=tk.RIGHT)
        
        content = tk.Frame(card, bg=COLORS["bg_card"])
        content.pack(fill=tk.X)
        
        preview_frame = tk.Frame(content, bg=COLORS["bg_card"], width=200, height=200)
        preview_frame.pack(side=tk.LEFT, padx=(0, 15))
        preview_frame.pack_propagate(False)
        
        img_path = record.get('output_path', '')
        if os.path.exists(img_path):
            try:
                img = Image.open(img_path)
                img.thumbnail((180, 180), Image.Resampling.LANCZOS)
                tk_img = ImageTk.PhotoImage(img)
                label = tk.Label(preview_frame, image=tk_img, bg=COLORS["bg_card"])
                label.image = tk_img
                label.pack(expand=True)
            except:
                tk.Label(preview_frame, text="无法加载", bg=COLORS["bg_card"], 
                        fg=COLORS["text_gray"]).pack(expand=True)
        else:
            tk.Label(preview_frame, text="文件不存在", bg=COLORS["bg_card"], 
                    fg=COLORS["text_gray"]).pack(expand=True)
        
        prompt_frame = tk.Frame(content, bg=COLORS["bg_card"])
        prompt_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 15))
        
        prompt_label_text = "风格转换提示词（可编辑）:" if is_imported else "生成提示词（可编辑）:"
        tk.Label(prompt_frame, text=prompt_label_text, bg=COLORS["bg_card"], 
                fg=COLORS["text_white"], font=("微软雅黑", 10, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        prompt_text = scrolledtext.ScrolledText(prompt_frame, wrap=tk.WORD, height=8,
                                                bg=COLORS["bg_dark"], fg=COLORS["text_white"],
                                                font=("Consolas", 9), relief="sunken", bd=2)
        prompt_text.pack(fill=tk.BOTH, expand=True)
        prompt_text.insert(tk.END, record.get('prompt', ''))
        
        record['_prompt_widget'] = prompt_text
        
        btn_frame = tk.Frame(content, bg=COLORS["bg_card"], width=150)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)
        btn_frame.pack_propagate(False)
        
        tk.Button(btn_frame, text="🔄 重新生成", bg=COLORS["accent_yellow"], fg=COLORS["bg_dark"],
                 font=("微软雅黑", 11, "bold"), relief="raised", bd=2,
                 activebackground="#ffdb4d", cursor="hand2",
                 command=lambda r=record: self.regenerate_texture(r)).pack(fill=tk.X, pady=3)
        
        if CV2_AVAILABLE and os.path.exists(img_path):
            tk.Button(btn_frame, text="🔧 算法无缝化", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                     font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                     activebackground="#66bb6a", cursor="hand2",
                     command=lambda p=img_path: self.make_seamless_math(p)).pack(fill=tk.X, pady=3)
            
            tk.Button(btn_frame, text="🎨 AI修复接缝", bg=COLORS["accent_purple"], fg=COLORS["text_white"],
                     font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                     activebackground="#ab47bc", cursor="hand2",
                     command=lambda r=record: self.make_seamless_ai(r)).pack(fill=tk.X, pady=3)
            
            tk.Button(btn_frame, text="🎭 风格转换", bg=COLORS["accent_orange"], fg=COLORS["text_white"],
                     font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                     activebackground="#ff7043", cursor="hand2",
                     command=lambda r=record: self.style_transfer_texture(r)).pack(fill=tk.X, pady=3)
        
        tk.Button(btn_frame, text="🗑️ 删除记录", bg=COLORS["accent_red"], fg=COLORS["text_white"],
                 font=("微软雅黑", 10), relief="raised", bd=2,
                 command=lambda idx=idx: self.delete_history_item(idx)).pack(fill=tk.X, pady=3)

    def regenerate_texture(self, record):
        """重新生成贴图"""
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        api_key = self.config.get("api_key", "")
        if not api_key:
            messagebox.showerror("错误", "请先配置 API Key！")
            return
        
        prompt_widget = record.get('_prompt_widget')
        if prompt_widget:
            new_prompt = prompt_widget.get(1.0, tk.END).strip()
        else:
            new_prompt = record.get('prompt', '')
        
        if not new_prompt:
            messagebox.showerror("错误", "提示词不能为空！")
            return
        
        self.is_working = True
        self.edit_progress.start()
        
        self.edit_status_text.config(state=tk.NORMAL)
        self.edit_status_text.delete(1.0, tk.END)
        self.edit_status_text.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=self._do_regenerate, args=(record, new_prompt, api_key), daemon=True)
        thread.start()

    def _do_regenerate(self, record, new_prompt, api_key):
        """执行重新生成"""
        try:
            base_url = self.config.get("base_url", DEFAULT_CONFIG["base_url"])
            draw_model = self.config.get("draw_model", DEFAULT_CONFIG["draw_model"])
            submit_url = f"{base_url}/images/generations"
            task_url = f"{base_url}/tasks"
            output_dir = "./output_textures"
            os.makedirs(output_dir, exist_ok=True)
            
            mat_name = record.get('material_name', f'regenerated_{int(time.time())}')
            
            self.root.after(0, lambda: self.log_edit(f"\n🔄 开始重新生成: {mat_name}", "info"))
            self.root.after(0, lambda: self.log_edit(f"   新提示词: {new_prompt[:80]}...", "info"))
            
            crop_base64 = record.get('crop_image_base64', '')
            if not crop_base64 and record.get('crop_image_path') and os.path.exists(record.get('crop_image_path')):
                with open(record.get('crop_image_path'), "rb") as f:
                    crop_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            if not crop_base64:
                self.root.after(0, lambda: self.log_edit("❌ 找不到采样图", "error"))
                return
            
            force_prefix = "CRITICAL: You MUST strictly follow the art style, color palette, lighting, and texture details of the provided reference image. "
            safe_suffix = ", CLOSE-UP MACRO VIEW, zoomed in, single continuous texture surface, perfectly SEAMLESS edges only, STRICTLY ORTHOGRAPHIC top-down projection, completely FLAT 2D surface, NO internal repetition, NO pre-tiled grid patterns inside the image, NO miniature repeating elements, NO perspective, NO foreshortening, NO horizon, NO walls, NO sky, ONLY single full-canvas diffuse color map, filling the entire image evenly with varied details"
            full_prompt = force_prefix + new_prompt + safe_suffix
            
            payload = {
                "model": draw_model,
                "prompt": full_prompt,
                "size": "1:1",
                "n": 1,
                "image_urls": [f"data:image/jpeg;base64,{crop_base64}"]
            }
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            
            self.root.after(0, lambda: self.log_edit("   📤 提交生成任务...", "info"))
            
            max_retries = 3
            for retry in range(max_retries):
                try:
                    submit_resp = requests.post(submit_url, headers=headers, json=payload, timeout=120).json()
                    break
                except (requests.exceptions.Timeout, requests.exceptions.ProxyError):
                    if retry < max_retries - 1:
                        time.sleep(2)
                    else:
                        raise
            
            if submit_resp.get("code") != 200:
                error_msg = submit_resp.get("message", "未知错误")
                self.root.after(0, lambda: self.log_edit(f"   ❌ 提交失败: {error_msg}", "error"))
                return
            
            task_id = submit_resp["data"][0]["task_id"]
            self.root.after(0, lambda: self.log_edit("   ⏳ 等待云端渲染...", "info"))
            
            max_wait = 60
            waited = 0
            img_url = None
            
            while waited < max_wait:
                task_resp = requests.get(f"{task_url}/{task_id}", headers=headers, timeout=30).json()
                
                if task_resp.get("code") == 200:
                    status = task_resp["data"]["status"]
                    
                    if status == "completed":
                        img_url = task_resp["data"]["result"]["images"][0]["url"][0]
                        break
                    elif status in ["failed", "cancelled"]:
                        self.root.after(0, lambda: self.log_edit("   ❌ 渲染失败", "error"))
                        return
                
                time.sleep(3)
                waited += 1
            
            if not img_url:
                self.root.after(0, lambda: self.log_edit("   ⏱️ 等待超时", "error"))
                return
            
            img_data = requests.get(img_url, timeout=60).content
            timestamp = int(time.time())
            save_name = f"{mat_name}_v2_{timestamp}.png"
            save_path = os.path.join(output_dir, save_name)
            
            with open(save_path, 'wb') as f:
                f.write(img_data)
            
            new_record = {
                "material_name": f"{mat_name}_v2",
                "prompt": new_prompt,
                "output_path": save_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "crop_image_base64": crop_base64,
                "crop_size": record.get('crop_size', 192),
                "concept_image_path": record.get('concept_image_path', '')
            }
            
            self.generation_history.append(new_record)
            self.save_generation_history()
            
            self.root.after(0, lambda: self.log_edit(f"   ✅ 已保存: {save_name}", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", f"重新生成成功！\n保存为: {save_name}"))
            self.root.after(0, self.refresh_edit_page)
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_edit(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"重新生成失败:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.edit_progress.stop())

    def make_seamless_math(self, image_path):
        """数学梯度融合法 - 强制无缝处理"""
        if not CV2_AVAILABLE:
            messagebox.showerror("错误", "OpenCV未安装，无法进行无缝处理！")
            return
        
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        self.is_working = True
        self.edit_progress.start()
        
        self.edit_status_text.config(state=tk.NORMAL)
        self.edit_status_text.delete(1.0, tk.END)
        self.edit_status_text.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=self._do_make_seamless_math, args=(image_path,), daemon=True)
        thread.start()

    def _do_make_seamless_math(self, image_path):
        """后台执行数学无缝融合"""
        try:
            self.root.after(0, lambda: self.log_edit(f"\n🔧 开始数学无缝化处理...", "info"))
            self.root.after(0, lambda: self.log_edit(f"   源文件: {os.path.basename(image_path)}", "info"))
            
            img_data = np.fromfile(image_path, dtype=np.uint8)
            img = cv2.imdecode(img_data, cv2.IMREAD_COLOR)
            
            if img is None:
                self.root.after(0, lambda: self.log_edit("❌ 无法读取图片！请检查路径。", "error"))
                return
            
            h, w = img.shape[:2]
            self.root.after(0, lambda: self.log_edit(f"   图片尺寸: {w}x{h}", "info"))
            
            # 1. 将图像在XY轴各平移50%（把接缝暴露到画面正中心）
            self.root.after(0, lambda: self.log_edit("   🔄 平移图像暴露接缝...", "info"))
            rolled_img = np.roll(img, shift=(h//2, w//2), axis=(0, 1))
            
            # 2. 制作钟形遮罩（中心亮、边缘暗）
            self.root.after(0, lambda: self.log_edit("   🎭 生成渐变融合遮罩...", "info"))
            y = np.linspace(-1, 1, h)
            x = np.linspace(-1, 1, w)
            xx, yy = np.meshgrid(x, y)
            
            mask = np.power(np.cos(np.pi/2 * xx) * np.cos(np.pi/2 * yy), 1.5)
            mask_3d = np.repeat(mask[:, :, np.newaxis], 3, axis=2)
            
            # 3. 融合：中心用原图，边缘用平移图
            self.root.after(0, lambda: self.log_edit("   🎨 融合图像...", "info"))
            blended = img * mask_3d + rolled_img * (1.0 - mask_3d)
            
            result = np.clip(blended, 0, 255).astype(np.uint8)
            
            output_dir = os.path.dirname(image_path)
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            save_name = f"{base_name}_math_seamless.png"
            save_path = os.path.join(output_dir, save_name)
            
            cv2.imencode('.png', result)[1].tofile(save_path)
            
            new_record = {
                "material_name": f"{base_name}_math",
                "prompt": "Math Gradient Seamless",
                "output_path": save_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            self.generation_history.append(new_record)
            self.save_generation_history()
            
            self.root.after(0, lambda: self.log_edit(f"   ✅ 无缝处理完成！", "success"))
            self.root.after(0, lambda: self.log_edit(f"   📁 保存为: {save_name}", "info"))
            self.root.after(0, lambda: messagebox.showinfo("完成", 
                f"数学无缝化处理完成！\n\n适用场景：泥土、草地、石头、沙子等有机材质\n保存位置: {save_path}"))
            self.root.after(0, self.refresh_edit_page)
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_edit(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"无缝处理失败:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.edit_progress.stop())

    def make_seamless_ai(self, record):
        """AI修复接缝法 - 针对强结构材质"""
        if not CV2_AVAILABLE:
            messagebox.showerror("错误", "OpenCV未安装！")
            return
        
        api_key = self.config.get("api_key", "")
        if not api_key:
            messagebox.showerror("错误", "请先配置 API Key！")
            return
        
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        self.is_working = True
        self.edit_progress.start()
        
        self.edit_status_text.config(state=tk.NORMAL)
        self.edit_status_text.delete(1.0, tk.END)
        self.edit_status_text.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=self._do_make_seamless_ai, args=(record, api_key), daemon=True)
        thread.start()

    def _do_make_seamless_ai(self, record, api_key):
        """后台执行AI修复接缝"""
        try:
            base_url = self.config.get("base_url", DEFAULT_CONFIG["base_url"])
            draw_model = self.config.get("draw_model", DEFAULT_CONFIG["draw_model"])
            submit_url = f"{base_url}/images/generations"
            task_url = f"{base_url}/tasks"
            
            image_path = record.get('output_path', '')
            if not os.path.exists(image_path):
                self.root.after(0, lambda: self.log_edit("❌ 找不到原图文件！", "error"))
                return
            
            self.root.after(0, lambda: self.log_edit(f"\n🎨 开始AI修复接缝...", "info"))
            self.root.after(0, lambda: self.log_edit(f"   源文件: {os.path.basename(image_path)}", "info"))
            
            img_data = np.fromfile(image_path, dtype=np.uint8)
            img = cv2.imdecode(img_data, cv2.IMREAD_COLOR)
            if img is None:
                self.root.after(0, lambda: self.log_edit("❌ 无法读取原图！", "error"))
                return
                
            h, w = img.shape[:2]
            rolled_img = np.roll(img, shift=(h//2, w//2), axis=(0, 1))
            
            # 抹除生硬接缝线
            self.root.after(0, lambda: self.log_edit("   🧹 抹除生硬接缝线，强制AI重绘...", "info"))
            
            inpaint_mask = np.zeros((h, w), dtype=np.uint8)
            thickness = max(4, int(min(w, h) * 0.05))
            cv2.line(inpaint_mask, (0, h//2), (w, h//2), 255, thickness=thickness)
            cv2.line(inpaint_mask, (w//2, 0), (w//2, h), 255, thickness=thickness)
            
            pre_fixed_img = cv2.inpaint(rolled_img, inpaint_mask, 3, cv2.INPAINT_TELEA)
            
            # 创建软边缘十字蒙版
            self.root.after(0, lambda: self.log_edit("   🎭 创建十字融合遮罩...", "info"))
            mask = np.zeros((h, w), dtype=np.float32)
            cv2.line(mask, (0, h//2), (w, h//2), 1.0, thickness=int(h*0.2))
            cv2.line(mask, (w//2, 0), (w//2, h), 1.0, thickness=int(w*0.2))
            mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=min(w,h)*0.05)
            
            temp_dir = "./temp"
            os.makedirs(temp_dir, exist_ok=True)
            rolled_path = os.path.join(temp_dir, "rolled_temp.jpg")
            cv2.imwrite(rolled_path, pre_fixed_img)
            
            with open(rolled_path, "rb") as f:
                rolled_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            self.root.after(0, lambda: self.log_edit("   📤 发送AI重绘请求...", "info"))
            original_prompt = record.get('prompt', 'texture')
            
            full_prompt = f"CRITICAL: Highly detailed {original_prompt}, completely FLAT 2D seamless repeating texture pattern. Orthographic top-down view. Fill in the blurry areas with sharp, continuous details. NO seams, NO hard lines, perfectly tileable."
            
            payload = {
                "model": draw_model,
                "prompt": full_prompt,
                "size": "1:1",
                "n": 1,
                "image_urls":[f"data:image/jpeg;base64,{rolled_base64}"]
            }
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            submit_resp = requests.post(submit_url, headers=headers, json=payload, timeout=120).json()
            
            if submit_resp.get("code") != 200:
                error_msg = submit_resp.get("message", "未知错误")
                self.root.after(0, lambda: self.log_edit(f"   ❌ AI请求失败: {error_msg}", "error"))
                return
            
            task_id = submit_resp["data"][0]["task_id"]
            self.root.after(0, lambda: self.log_edit("   ⏳ 等待AI生成...", "info"))
            
            max_wait = 60
            waited = 0
            img_url = None
            
            while waited < max_wait:
                task_resp = requests.get(f"{task_url}/{task_id}", headers=headers, timeout=30).json()
                if task_resp.get("code") == 200:
                    status = task_resp["data"]["status"]
                    if status == "completed":
                        img_url = task_resp["data"]["result"]["images"][0]["url"][0]
                        break
                    elif status in["failed", "cancelled"]:
                        self.root.after(0, lambda: self.log_edit("   ❌ AI生成失败", "error"))
                        return
                time.sleep(3)
                waited += 1
                if waited % 3 == 0:
                    self.root.after(0, lambda w=waited: self.log_edit(f"   ⏳ 仍在处理... ({w*3}秒)", "info"))
            
            if not img_url:
                self.root.after(0, lambda: self.log_edit("   ⏱️ 等待超时", "error"))
                return
            
            # 获取AI结果后进行智能裁剪融合
            self.root.after(0, lambda: self.log_edit("   🔄 融合AI修复结果与原图边界...", "info"))
            resp_img_data = requests.get(img_url, timeout=60).content
            ai_img_array = np.frombuffer(resp_img_data, dtype=np.uint8)
            ai_img = cv2.imdecode(ai_img_array, cv2.IMREAD_COLOR)
            
            if ai_img.shape[:2] != (h, w):
                ai_img = cv2.resize(ai_img, (w, h))
                
            mask_3d = np.repeat(mask[:, :, np.newaxis], 3, axis=2)
            fixed_rolled = ai_img * mask_3d + rolled_img * (1.0 - mask_3d)
            
            final_img = np.roll(fixed_rolled, shift=(-(h//2), -(w//2)), axis=(0, 1))
            final_img = np.clip(final_img, 0, 255).astype(np.uint8)
            
            output_dir = os.path.dirname(image_path)
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            save_name = f"{base_name}_ai_seamless.png"
            save_path = os.path.join(output_dir, save_name)
            
            cv2.imencode('.png', final_img)[1].tofile(save_path)
            
            new_record = {
                "material_name": f"{base_name}_ai_seamless",
                "prompt": record.get('prompt', 'AI Seamless Fixed'),
                "output_path": save_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            self.generation_history.append(new_record)
            self.save_generation_history()
            
            self.root.after(0, lambda: self.log_edit(f"   ✅ AI修复完成！", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", f"AI接缝修复完成！\n\n保存位置: {save_path}"))
            self.root.after(0, self.refresh_edit_page)
            try: os.remove(rolled_path)
            except: pass
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_edit(f"❌ 错误: {err}", "error"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.edit_progress.stop())

    def style_transfer_texture(self, record):
        """风格转换 - 将贴图转换成概念图风格"""
        api_key = self.config.get("api_key", "")
        if not api_key:
            messagebox.showerror("错误", "请先配置 API Key！")
            return
        
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        prompt_widget = record.get('_prompt_widget')
        if prompt_widget:
            new_prompt = prompt_widget.get(1.0, tk.END).strip()
        else:
            new_prompt = record.get('prompt', '')
        
        if not new_prompt:
            messagebox.showerror("错误", "提示词不能为空！")
            return
        
        if messagebox.askyesno("确认", f"将使用以下提示词进行风格转换:\n\n{new_prompt[:100]}...\n\n是否继续？"):
            self.is_working = True
            self.edit_progress.start()
            
            self.edit_status_text.config(state=tk.NORMAL)
            self.edit_status_text.delete(1.0, tk.END)
            self.edit_status_text.config(state=tk.DISABLED)
            
            thread = threading.Thread(target=self._do_style_transfer, 
                                      args=(record, new_prompt, api_key), daemon=True)
            thread.start()

    def _do_style_transfer(self, record, prompt, api_key):
        """后台执行风格转换"""
        try:
            base_url = self.config.get("base_url", DEFAULT_CONFIG["base_url"])
            draw_model = self.config.get("draw_model", DEFAULT_CONFIG["draw_model"])
            submit_url = f"{base_url}/images/generations"
            task_url = f"{base_url}/tasks"
            output_dir = "./output_textures"
            os.makedirs(output_dir, exist_ok=True)
            
            mat_name = record.get('material_name', f'styled_{int(time.time())}')
            img_path = record.get('output_path', '')
            
            self.root.after(0, lambda: self.log_edit(f"\n🎨 开始风格转换: {mat_name}", "info"))
            self.root.after(0, lambda: self.log_edit(f"   提示词: {prompt[:80]}...", "info"))
            
            if not os.path.exists(img_path):
                self.root.after(0, lambda: self.log_edit("❌ 找不到原图文件！", "error"))
                return
            
            with open(img_path, "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            force_prefix = "CRITICAL: Transform this texture to match the concept art style while maintaining the original pattern and details. "
            safe_suffix = ", CLOSE-UP MACRO VIEW, zoomed in, single continuous texture surface, perfectly SEAMLESS edges only, STRICTLY ORTHOGRAPHIC top-down projection, completely FLAT 2D surface, NO internal repetition, NO pre-tiled grid patterns, NO perspective, NO foreshortening, NO horizon, NO walls, NO sky, ONLY single full-canvas diffuse color map"
            full_prompt = force_prefix + prompt + safe_suffix
            
            payload = {
                "model": draw_model,
                "prompt": full_prompt,
                "size": "1:1",
                "n": 1,
                "image_urls": [f"data:image/png;base64,{img_base64}"]
            }
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            
            self.root.after(0, lambda: self.log_edit("   📤 提交风格转换任务...", "info"))
            
            max_retries = 3
            for retry in range(max_retries):
                try:
                    submit_resp = requests.post(submit_url, headers=headers, json=payload, timeout=120).json()
                    break
                except (requests.exceptions.Timeout, requests.exceptions.ProxyError):
                    if retry < max_retries - 1:
                        time.sleep(2)
                    else:
                        raise
            
            if submit_resp.get("code") != 200:
                error_msg = submit_resp.get("message", "未知错误")
                self.root.after(0, lambda: self.log_edit(f"   ❌ 提交失败: {error_msg}", "error"))
                return
            
            task_id = submit_resp["data"][0]["task_id"]
            self.root.after(0, lambda: self.log_edit("   ⏳ 等待AI处理...", "info"))
            
            max_wait = 80
            waited = 0
            img_url = None
            
            while waited < max_wait:
                task_resp = requests.get(f"{task_url}/{task_id}", headers=headers, timeout=30).json()
                
                if task_resp.get("code") == 200:
                    status = task_resp["data"]["status"]
                    
                    if status == "completed":
                        img_url = task_resp["data"]["result"]["images"][0]["url"][0]
                        break
                    elif status in ["failed", "cancelled"]:
                        self.root.after(0, lambda: self.log_edit("   ❌ AI处理失败", "error"))
                        return
                
                time.sleep(3)
                waited += 1
                if waited % 3 == 0:
                    self.root.after(0, lambda w=waited: self.log_edit(f"   ⏳ 仍在处理中... ({w*3}秒)", "info"))
            
            if not img_url:
                self.root.after(0, lambda: self.log_edit("   ⏱️ 等待超时", "error"))
                return
            
            img_data = requests.get(img_url, timeout=60).content
            timestamp = int(time.time())
            save_name = f"{mat_name}_styled_{timestamp}.png"
            save_path = os.path.join(output_dir, save_name)
            
            with open(save_path, 'wb') as f:
                f.write(img_data)
            
            new_record = {
                "material_name": f"{mat_name}_styled",
                "prompt": prompt,
                "output_path": save_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "crop_image_base64": img_base64,
                "crop_size": record.get('crop_size', 512),
                "is_imported_for_edit": True
            }
            
            self.generation_history.append(new_record)
            self.save_generation_history()
            
            self.root.after(0, lambda: self.log_edit(f"   ✅ 风格转换完成: {save_name}", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", f"风格转换成功！\n保存为: {save_name}"))
            self.root.after(0, self.refresh_edit_page)
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_edit(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"风格转换失败:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.edit_progress.stop())

    def delete_history_item(self, idx):
        """删除历史记录"""
        if 0 <= idx < len(self.generation_history):
            if messagebox.askyesno("确认", "确定要删除这条记录吗？"):
                del self.generation_history[idx]
                self.save_generation_history()
                self.refresh_edit_page()

    def import_custom_texture(self):
        """导入自定义颜色贴图到PBR页面"""
        file_path = filedialog.askopenfilename(
            title="选择颜色贴图 (Albedo)",
            filetypes=[("图片文件", "*.png;*.jpg;*.jpeg;*.bmp;*.tga")]
        )
        if not file_path:
            return
        
        try:
            img = Image.open(file_path).convert("RGB")
            output_dir = "./output_textures"
            os.makedirs(output_dir, exist_ok=True)
            
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            timestamp = int(time.time())
            save_name = f"Imported_{base_name}_{timestamp}.png"
            save_path = os.path.join(output_dir, save_name)
            
            img.save(save_path, "PNG")
            
            record = {
                "material_name": base_name,
                "output_path": save_path,
                "original_path": file_path,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "is_imported": True
            }
            self.imported_textures.append(record)
            self.save_imported_textures()
            
            self.log_pbr(f"✅ 导入贴图: {base_name}", "success")
            self.refresh_pbr_page()
            
            messagebox.showinfo("成功", f"导入成功！\n\n贴图: {base_name}\n尺寸: {img.size[0]}x{img.size[1]}")
            
        except Exception as e:
            messagebox.showerror("错误", f"导入失败: {e}")

    def refresh_pbr_page(self):
        """刷新PBR页面"""
        for widget in self.pbr_list_frame.winfo_children():
            widget.destroy()
        
        history = self.load_generation_history()
        self.imported_textures = self.load_imported_textures()
        
        all_textures = []
        for idx, record in enumerate(history):
            record['_source'] = 'generated'
            record['_index'] = idx
            all_textures.append(record)
        
        for idx, record in enumerate(self.imported_textures):
            record['_source'] = 'imported'
            record['_index'] = idx
            all_textures.append(record)
        
        if not all_textures:
            tk.Label(self.pbr_list_frame, text="暂无贴图\n\n请在「生成贴图」页面创建AI贴图\n或点击「📁 导入颜色贴图」按钮导入自己的贴图", 
                    bg=COLORS["bg_dark"], fg=COLORS["text_gray"],
                    font=("微软雅黑", 14), justify=tk.CENTER).pack(pady=100)
            return
        
        for record in all_textures:
            self.create_pbr_card(record)

    def create_pbr_card(self, record):
        """创建PBR贴图卡片"""
        card = tk.Frame(self.pbr_list_frame, bg=COLORS["bg_card"], padx=15, pady=15,
                       highlightbackground=COLORS["border"], highlightthickness=2)
        card.pack(fill=tk.X, pady=5)
        
        source = record.get('_source', 'generated')
        idx = record.get('_index', 0)
        is_imported = source == 'imported'
        
        header = tk.Frame(card, bg=COLORS["bg_card"])
        header.pack(fill=tk.X, pady=(0, 10))
        
        mat_name = record.get('material_name', 'Unknown')
        source_label = "📁 导入" if is_imported else "🤖 AI生成"
        source_color = COLORS["accent_green"] if is_imported else COLORS["accent_purple"]
        
        tk.Label(header, text=f"#{idx+1}: {mat_name}", 
                bg=COLORS["bg_card"], fg=source_color,
                font=("微软雅黑", 12, "bold")).pack(side=tk.LEFT)
        
        tk.Label(header, text=source_label, 
                bg=COLORS["bg_card"], fg=source_color,
                font=("微软雅黑", 9)).pack(side=tk.LEFT, padx=10)
        
        albedo_path = record.get('output_path', '')
        if os.path.exists(albedo_path):
            try:
                img = Image.open(albedo_path)
                img.thumbnail((150, 150), Image.Resampling.LANCZOS)
                tk_img = ImageTk.PhotoImage(img)
                label = tk.Label(header, image=tk_img, bg=COLORS["bg_card"])
                label.image = tk_img
                label.pack(side=tk.RIGHT, padx=10)
            except:
                pass
        
        output_dir = os.path.dirname(albedo_path)
        base_name = os.path.splitext(os.path.basename(albedo_path))[0]
        
        roughness_exists = os.path.exists(os.path.join(output_dir, f"{base_name}_Roughness.png"))
        ao_exists = os.path.exists(os.path.join(output_dir, f"{base_name}_AO.png"))
        normal_exists = os.path.exists(os.path.join(output_dir, f"{base_name}_Normal.png"))
        
        pbr_frame = tk.Frame(card, bg=COLORS["bg_card"])
        pbr_frame.pack(fill=tk.X, pady=10)
        
        self.create_pbr_preview(pbr_frame, "Albedo\n(颜色)", albedo_path, COLORS["accent_yellow"])
        
        roughness_path = os.path.join(output_dir, f"{base_name}_Roughness.png") if roughness_exists else None
        self.create_pbr_preview(pbr_frame, "Roughness\n(粗糙度)", roughness_path, COLORS["text_gray"])
        
        ao_path = os.path.join(output_dir, f"{base_name}_AO.png") if ao_exists else None
        self.create_pbr_preview(pbr_frame, "AO\n(环境光遮蔽)", ao_path, COLORS["text_white"])
        
        normal_path = os.path.join(output_dir, f"{base_name}_Normal.png") if normal_exists else None
        self.create_pbr_preview(pbr_frame, "Normal\n(法线)", normal_path, COLORS["accent_blue"])
        
        btn_frame = tk.Frame(card, bg=COLORS["bg_card"])
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        if os.path.exists(albedo_path):
            if CV2_AVAILABLE:
                tk.Button(btn_frame, text="🔮 算法生成PBR", bg=COLORS["accent_purple"], fg=COLORS["text_white"],
                         font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                         activebackground="#ab47bc", cursor="hand2",
                         command=lambda p=albedo_path: self.generate_pbr_maps(p)).pack(side=tk.LEFT, padx=3)
            
            tk.Button(btn_frame, text="🤖 AI生成PBR", bg=COLORS["accent_cyan"], fg=COLORS["bg_dark"],
                     font=("微软雅黑", 10, "bold"), relief="raised", bd=2,
                     activebackground="#00e5ff", cursor="hand2",
                     command=lambda p=albedo_path: self.show_ai_pbr_dialog(p)).pack(side=tk.LEFT, padx=3)
        
        if roughness_exists or ao_exists or normal_exists:
            tk.Button(btn_frame, text="🗑️ 删除PBR贴图", bg=COLORS["accent_red"], fg=COLORS["text_white"],
                     font=("微软雅黑", 10), relief="raised", bd=2,
                     command=lambda b=base_name, d=output_dir: self.delete_pbr_maps(b, d)).pack(side=tk.LEFT, padx=3)

    def create_pbr_preview(self, parent, label, img_path, border_color):
        """创建PBR贴图预览"""
        frame = tk.Frame(parent, bg=COLORS["bg_card"], padx=5)
        frame.pack(side=tk.LEFT, padx=10)
        
        tk.Label(frame, text=label, bg=COLORS["bg_card"], fg=COLORS["text_white"],
                font=("微软雅黑", 9, "bold"), justify=tk.CENTER).pack()
        
        preview_frame = tk.Frame(frame, bg=border_color, padx=2, pady=2)
        preview_frame.pack(pady=5)
        
        inner_frame = tk.Frame(preview_frame, bg=COLORS["bg_dark"], width=120, height=120)
        inner_frame.pack()
        inner_frame.pack_propagate(False)
        
        if img_path and os.path.exists(img_path):
            try:
                img = Image.open(img_path)
                img.thumbnail((116, 116), Image.Resampling.LANCZOS)
                tk_img = ImageTk.PhotoImage(img)
                label_img = tk.Label(inner_frame, image=tk_img, bg=COLORS["bg_dark"])
                label_img.image = tk_img
                label_img.pack(expand=True)
            except:
                tk.Label(inner_frame, text="无法\n加载", bg=COLORS["bg_dark"], 
                        fg=COLORS["text_gray"], font=("微软雅黑", 9)).pack(expand=True)
        else:
            tk.Label(inner_frame, text="未生成", bg=COLORS["bg_dark"], 
                    fg=COLORS["text_gray"], font=("微软雅黑", 9)).pack(expand=True)

    def generate_pbr_maps(self, albedo_path):
        """生成PBR贴图"""
        if not CV2_AVAILABLE:
            messagebox.showerror("错误", "OpenCV未安装，无法生成PBR贴图！")
            return
        
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        self.is_working = True
        self.pbr_progress.start()
        
        self.pbr_status_text.config(state=tk.NORMAL)
        self.pbr_status_text.delete(1.0, tk.END)
        self.pbr_status_text.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=self._do_generate_pbr, args=(albedo_path,), daemon=True)
        thread.start()

    def _do_generate_pbr(self, albedo_path):
        """后台生成PBR贴图"""
        try:
            self.root.after(0, lambda: self.log_pbr(f"\n🔮 开始生成PBR贴图套装...", "info"))
            self.root.after(0, lambda: self.log_pbr(f"   源文件: {os.path.basename(albedo_path)}", "info"))
            
            img_data = np.fromfile(albedo_path, dtype=np.uint8)
            img = cv2.imdecode(img_data, cv2.IMREAD_COLOR)
            if img is None:
                self.root.after(0, lambda: self.log_pbr("❌ 无法读取图片文件！", "error"))
                return
            
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            output_dir = os.path.dirname(albedo_path)
            base_name = os.path.splitext(os.path.basename(albedo_path))[0]
            
            # 1. 计算粗糙度贴图
            self.root.after(0, lambda: self.log_pbr("   ⚙️ 计算 Roughness (粗糙度)...", "info"))
            roughness = cv2.bitwise_not(gray)
            roughness = cv2.convertScaleAbs(roughness, alpha=1.2, beta=-30)
            rough_path = os.path.join(output_dir, f"{base_name}_Roughness.png")
            cv2.imencode('.png', roughness)[1].tofile(rough_path)
            self.root.after(0, lambda: self.log_pbr(f"   ✅ Roughness: {os.path.basename(rough_path)}", "success"))
            
            # 2. 计算AO贴图
            self.root.after(0, lambda: self.log_pbr("   ⚙️ 计算 AO (环境光遮蔽)...", "info"))
            blur = cv2.GaussianBlur(gray, (15, 15), 0)
            ao = cv2.divide(gray, blur, scale=255)
            ao = cv2.convertScaleAbs(ao, alpha=1.5, beta=-50)
            ao_path = os.path.join(output_dir, f"{base_name}_AO.png")
            cv2.imencode('.png', ao)[1].tofile(ao_path)
            self.root.after(0, lambda: self.log_pbr(f"   ✅ AO: {os.path.basename(ao_path)}", "success"))
            
            # 3. 计算法线贴图
            self.root.after(0, lambda: self.log_pbr("   ⚙️ 计算 Normal (法线)...", "info"))
            smooth_gray = cv2.GaussianBlur(gray, (3, 3), 0)
            
            sobel_x = cv2.Sobel(smooth_gray, cv2.CV_64F, 1, 0, ksize=3)
            sobel_y = cv2.Sobel(smooth_gray, cv2.CV_64F, 0, 1, ksize=3)
            
            intensity = 40.0
            sobel_z = np.ones_like(sobel_x) * intensity
            
            length = np.sqrt(sobel_x**2 + sobel_y**2 + sobel_z**2)
            normal_x = sobel_x / length
            normal_y = sobel_y / length
            normal_z = sobel_z / length
            
            normal_bgr = np.zeros_like(img, dtype=np.uint8)
            normal_bgr[:,:,0] = np.clip((normal_z + 1.0) / 2.0 * 255.0, 0, 255)
            normal_bgr[:,:,1] = np.clip((-normal_y + 1.0) / 2.0 * 255.0, 0, 255)
            normal_bgr[:,:,2] = np.clip((normal_x + 1.0) / 2.0 * 255.0, 0, 255)
            
            normal_path = os.path.join(output_dir, f"{base_name}_Normal.png")
            cv2.imencode('.png', normal_bgr)[1].tofile(normal_path)
            self.root.after(0, lambda: self.log_pbr(f"   ✅ Normal: {os.path.basename(normal_path)}", "success"))
            
            self.root.after(0, lambda: self.log_pbr(f"\n🎉 PBR贴图套装生成完成！", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", f"PBR贴图生成完成！\n\n保存位置: {output_dir}"))
            self.root.after(0, self.refresh_pbr_page)
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_pbr(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"PBR生成失败:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.pbr_progress.stop())
    
    def show_ai_pbr_dialog(self, albedo_path):
        """显示AI生成PBR选择对话框"""
        api_key = self.config.get("api_key", "")
        if not api_key:
            messagebox.showerror("错误", "请先配置 API Key！")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("🤖 AI生成PBR贴图")
        dialog.geometry("400x350")
        dialog.configure(bg=COLORS["bg_card"])
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="选择要生成的PBR贴图类型", 
                bg=COLORS["bg_card"], fg=COLORS["accent_cyan"],
                font=("微软雅黑", 14, "bold")).pack(pady=15)
        
        var_normal = tk.BooleanVar(value=True)
        var_roughness = tk.BooleanVar(value=True)
        var_ao = tk.BooleanVar(value=True)
        var_displacement = tk.BooleanVar(value=True)
        
        check_frame = tk.Frame(dialog, bg=COLORS["bg_card"])
        check_frame.pack(pady=10)
        
        tk.Checkbutton(check_frame, text="🟣 Normal Map (法线贴图)", variable=var_normal,
                      bg=COLORS["bg_card"], fg=COLORS["text_white"],
                      selectcolor=COLORS["bg_dark"], font=("微软雅黑", 11),
                      activebackground=COLORS["bg_card"]).pack(anchor=tk.W, pady=5)
        
        tk.Checkbutton(check_frame, text="⚪ Roughness Map (粗糙度)", variable=var_roughness,
                      bg=COLORS["bg_card"], fg=COLORS["text_white"],
                      selectcolor=COLORS["bg_dark"], font=("微软雅黑", 11),
                      activebackground=COLORS["bg_card"]).pack(anchor=tk.W, pady=5)
        
        tk.Checkbutton(check_frame, text="⚫ AO Map (环境光遮蔽)", variable=var_ao,
                      bg=COLORS["bg_card"], fg=COLORS["text_white"],
                      selectcolor=COLORS["bg_dark"], font=("微软雅黑", 11),
                      activebackground=COLORS["bg_card"]).pack(anchor=tk.W, pady=5)
        
        tk.Checkbutton(check_frame, text="🔲 Displacement Map (置换贴图)", variable=var_displacement,
                      bg=COLORS["bg_card"], fg=COLORS["text_white"],
                      selectcolor=COLORS["bg_dark"], font=("微软雅黑", 11),
                      activebackground=COLORS["bg_card"]).pack(anchor=tk.W, pady=5)
        
        tk.Label(dialog, text="💡 AI将根据颜色图生成对应的PBR贴图", 
                bg=COLORS["bg_card"], fg=COLORS["text_gray"],
                font=("微软雅黑", 9)).pack(pady=10)
        
        btn_frame = tk.Frame(dialog, bg=COLORS["bg_card"])
        btn_frame.pack(pady=15)
        
        def on_confirm():
            selected = {
                "normal": var_normal.get(),
                "roughness": var_roughness.get(),
                "ao": var_ao.get(),
                "displacement": var_displacement.get()
            }
            if not any(selected.values()):
                messagebox.showwarning("提示", "请至少选择一种贴图类型！")
                return
            dialog.destroy()
            self.generate_ai_pbr_maps(albedo_path, selected)
        
        tk.Button(btn_frame, text="✅ 开始生成", bg=COLORS["accent_green"], fg=COLORS["text_white"],
                 font=("微软雅黑", 11, "bold"), relief="raised", bd=2,
                 command=on_confirm).pack(side=tk.LEFT, padx=10)
        
        tk.Button(btn_frame, text="❌ 取消", bg=COLORS["accent_red"], fg=COLORS["text_white"],
                 font=("微软雅黑", 11), relief="raised", bd=2,
                 command=dialog.destroy).pack(side=tk.LEFT, padx=10)
    
    def generate_ai_pbr_maps(self, albedo_path, selected):
        """生成AI PBR贴图"""
        if self.is_working:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候...")
            return
        
        self.is_working = True
        self.pbr_progress.start()
        
        self.pbr_status_text.config(state=tk.NORMAL)
        self.pbr_status_text.delete(1.0, tk.END)
        self.pbr_status_text.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=self._do_generate_ai_pbr, 
                                  args=(albedo_path, selected), daemon=True)
        thread.start()
    
    def _do_generate_ai_pbr(self, albedo_path, selected):
        """后台生成AI PBR贴图"""
        try:
            base_url = self.config.get("base_url", DEFAULT_CONFIG["base_url"])
            draw_model = self.config.get("draw_model", DEFAULT_CONFIG["draw_model"])
            api_key = self.config.get("api_key", "")
            submit_url = f"{base_url}/images/generations"
            task_url = f"{base_url}/tasks"
            
            output_dir = os.path.dirname(albedo_path)
            base_name = os.path.splitext(os.path.basename(albedo_path))[0]
            
            self.root.after(0, lambda: self.log_pbr(f"\n🤖 开始AI生成PBR贴图...", "info"))
            self.root.after(0, lambda: self.log_pbr(f"   源文件: {os.path.basename(albedo_path)}", "info"))
            
            with open(albedo_path, "rb") as f:
                albedo_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            pbr_types = []
            if selected.get("normal"):
                pbr_types.append(("Normal", "Generate a Tangent Space Normal map (classic blue/purple colors, accurately representing the bumps, cracks, and bevels of the exact same pattern) texture map"))
            if selected.get("roughness"):
                pbr_types.append(("Roughness", "Generate a Roughness map (grayscale, capturing the surface glossiness) texture map"))
            if selected.get("ao"):
                pbr_types.append(("AO", "Generate an Ambient Occlusion map texture map"))
            if selected.get("displacement"):
                pbr_types.append(("Displacement", "Generate a Displacement Map texture map"))
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            
            for pbr_name, pbr_prompt in pbr_types:
                self.root.after(0, lambda n=pbr_name: self.log_pbr(f"\n🎨 生成 {n} Map...", "info"))
                
                full_prompt = f"CRITICAL: {pbr_prompt}. Based on the provided albedo texture. STAY FAITHFUL to the original pattern, shapes, and details. Generate ONLY the {pbr_name} map, no other channels. SEAMLESS, TILEABLE texture."
                
                payload = {
                    "model": draw_model,
                    "prompt": full_prompt,
                    "size": "1:1",
                    "n": 1,
                    "image_urls": [f"data:image/png;base64,{albedo_base64}"]
                }
                
                self.root.after(0, lambda: self.log_pbr(f"   📤 提交{pbr_name}生成任务...", "info"))
                
                submit_resp = None
                max_submit_retries = 3
                for retry in range(max_submit_retries):
                    try:
                        submit_resp = requests.post(submit_url, headers=headers, json=payload, timeout=180).json()
                        break
                    except (requests.exceptions.ProxyError, requests.exceptions.ConnectionError) as e:
                        if retry < max_submit_retries - 1:
                            self.root.after(0, lambda n=pbr_name, r=retry+1: 
                                self.log_pbr(f"   ⚠️ {n}网络错误，第{r}次重试...", "warning"))
                            time.sleep(3)
                        else:
                            self.root.after(0, lambda n=pbr_name, err=str(e): 
                                self.log_pbr(f"   ❌ {n}网络连接失败: {err}", "error"))
                            submit_resp = None
                            break
                    except requests.exceptions.Timeout:
                        if retry < max_submit_retries - 1:
                            self.root.after(0, lambda n=pbr_name, r=retry+1: 
                                self.log_pbr(f"   ⚠️ {n}请求超时，第{r}次重试...", "warning"))
                            time.sleep(3)
                        else:
                            self.root.after(0, lambda n=pbr_name: 
                                self.log_pbr(f"   ❌ {n}请求超时", "error"))
                            submit_resp = None
                            break
                
                if submit_resp is None:
                    continue
                
                if submit_resp.get("code") != 200:
                    error_msg = submit_resp.get("message", "未知错误")
                    self.root.after(0, lambda n=pbr_name, e=error_msg: 
                        self.log_pbr(f"   ❌ {n}提交失败: {e}", "error"))
                    continue
                
                task_id = submit_resp["data"][0]["task_id"]
                
                max_wait = 80
                waited = 0
                img_url = None
                consecutive_errors = 0
                
                while waited < max_wait:
                    try:
                        task_resp = requests.get(f"{task_url}/{task_id}", headers=headers, timeout=30).json()
                        consecutive_errors = 0
                        
                        if task_resp.get("code") == 200:
                            status = task_resp["data"]["status"]
                            
                            if status == "completed":
                                img_url = task_resp["data"]["result"]["images"][0]["url"][0]
                                break
                            elif status in ["failed", "cancelled"]:
                                self.root.after(0, lambda n=pbr_name: 
                                    self.log_pbr(f"   ❌ {n}生成失败", "error"))
                                break
                    except (requests.exceptions.ProxyError, requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                        consecutive_errors += 1
                        if consecutive_errors >= 3:
                            self.root.after(0, lambda n=pbr_name: 
                                self.log_pbr(f"   ❌ {n}查询连接失败，跳过", "error"))
                            break
                        self.root.after(0, lambda n=pbr_name: 
                            self.log_pbr(f"   ⚠️ {n}查询网络波动，重试...", "warning"))
                    
                    time.sleep(3)
                    waited += 1
                    if waited % 3 == 0:
                        self.root.after(0, lambda n=pbr_name, w=waited: 
                            self.log_pbr(f"   ⏳ {n}处理中... ({w*3}秒)", "info"))
                
                if not img_url:
                    self.root.after(0, lambda n=pbr_name: 
                        self.log_pbr(f"   ⏱️ {n}等待超时", "error"))
                    continue
                
                img_data = None
                max_download_retries = 3
                for retry in range(max_download_retries):
                    try:
                        img_data = requests.get(img_url, timeout=60).content
                        break
                    except (requests.exceptions.ProxyError, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                        if retry < max_download_retries - 1:
                            time.sleep(2)
                        else:
                            self.root.after(0, lambda n=pbr_name: 
                                self.log_pbr(f"   ❌ {n}下载失败", "error"))
                            break
                
                if img_data is None:
                    continue
                
                save_name = f"{base_name}_{pbr_name}_AI.png"
                save_path = os.path.join(output_dir, save_name)
                
                with open(save_path, 'wb') as f:
                    f.write(img_data)
                
                self.root.after(0, lambda n=pbr_name, s=save_name: 
                    self.log_pbr(f"   ✅ {n}: {s}", "success"))
                
                time.sleep(1)
            
            self.root.after(0, lambda: self.log_pbr(f"\n🎉 AI PBR贴图生成完成！", "success"))
            self.root.after(0, lambda: messagebox.showinfo("完成", 
                f"AI PBR贴图生成完成！\n\n保存位置: {output_dir}"))
            self.root.after(0, self.refresh_pbr_page)
            
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log_pbr(f"❌ 错误: {err}", "error"))
            self.root.after(0, lambda err=str(e): messagebox.showerror("错误", f"AI PBR生成失败:\n{err}"))
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.pbr_progress.stop())
    
    def delete_pbr_maps(self, base_name, output_dir):
        """删除PBR贴图"""
        if messagebox.askyesno("确认", "确定要删除这套PBR贴图吗？"):
            try:
                files_to_delete = [
                    os.path.join(output_dir, f"{base_name}_Roughness.png"),
                    os.path.join(output_dir, f"{base_name}_AO.png"),
                    os.path.join(output_dir, f"{base_name}_Normal.png"),
                    os.path.join(output_dir, f"{base_name}_Roughness_AI.png"),
                    os.path.join(output_dir, f"{base_name}_AO_AI.png"),
                    os.path.join(output_dir, f"{base_name}_Normal_AI.png"),
                    os.path.join(output_dir, f"{base_name}_Displacement_AI.png"),
                ]
                for f in files_to_delete:
                    if os.path.exists(f):
                        os.remove(f)
                self.refresh_pbr_page()
                self.log_pbr(f"🗑️ 已删除PBR贴图: {base_name}", "warning")
            except Exception as e:
                messagebox.showerror("错误", f"删除失败: {e}")


def main():
    root = tk.Tk()
    app = TextureAgentApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
