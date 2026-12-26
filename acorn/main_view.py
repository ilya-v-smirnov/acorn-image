
import ctypes
import os
import sys
import tkinter as tk
from tkinter import ttk
from . import scaling
from .application_cellcounter import CellCounterApp
from .application_woundassay import WoundAssay
from .application_cellconfluent import CellConfluentAssay
from .models import AppModel, ROOT


class MainView(tk.Frame):

    def __init__(self, parent, *args, **kwargs):
        self.app_model = AppModel()
        self.cell_counter_view = None
        self.wound_assay_view = None
        super().__init__(parent, *args, **kwargs)
        title = ttk.Label(self, text='Acorn Image', 
                         font="AcornTitleFont")
        button_wound_assay = ttk.Button(self, text='Wound Assay',
                                        command=self.start_wound_assay)
        button_cell_counter = ttk.Button(self, text='Cell Counter',
                                        command=self.start_cell_counter)                                        
        button_cell_confluent = ttk.Button(self, text='Cell Confluent',
                                           command=self.start_cell_confluent)
        title.pack(side=tk.TOP, fill=tk.BOTH, pady=10)
        button_cell_confluent.pack(side=tk.BOTTOM, fill=tk.X, padx=10)
        button_wound_assay.pack(side=tk.BOTTOM, fill=tk.X, padx=10)
        button_cell_counter.pack(side=tk.BOTTOM, fill=tk.X, padx=10)

    def start_cell_counter(self):
        self.cell_counter_view = tk.Toplevel(self)
        self.cell_counter_view.title('Cell Counter')
        cell_counter = CellCounterApp(self.cell_counter_view, **self.app_model())
        cell_counter.pack()
        self._finish_window(self.cell_counter_view)

    def start_wound_assay(self):
        self.wound_assay_view = tk.Toplevel(self)
        self.wound_assay_view.title('Wound Assay')
        wound_assay = WoundAssay(self.wound_assay_view, **self.app_model())
        wound_assay.pack()
        self._finish_window(self.wound_assay_view)

    def start_cell_confluent(self):
        self.confluent_assay_view = tk.Toplevel(self)
        self.confluent_assay_view.title('Cell Confluent Assay')
        confluent_assay = CellConfluentAssay(self.confluent_assay_view, **self.app_model())
        confluent_assay.pack()
        self._finish_window(self.confluent_assay_view)

    def _finish_window(self, window):
        scaling.apply(window)
        scaling.ResizableWindow(window)
        window.grab_set()


# Height of an assay window with its title bar, in pixels without scaling.
ASSAY_HEIGHT = 760


def too_tall_for_screen():
    """
    Tells whether Windows scaling makes the assay windows taller than the screen.
    Has to be called before the process is declared DPI aware.
    """
    if sys.platform != 'win32':
        return False
    area = (ctypes.c_long * 4)()  # left, top, right, bottom
    SPI_GETWORKAREA = 48
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, area, 0)
    return area[3] - area[1] < ASSAY_HEIGHT


class AcornImage(tk.Tk):
    
    def __init__(self, *args, **kwargs):
        shrink = too_tall_for_screen()
        if shrink:
            # Windows then stops enlarging the windows.
            ctypes.windll.user32.SetProcessDPIAware()
        super().__init__(*args, **kwargs)
        if shrink:
            # Text keeps its size relative to the images, which are set in pixels.
            self.tk.call('tk', 'scaling', 96 / 72)
        self.title('Acorn Image')
        scaling.init(self)
        # Widened after shrinking, or the title does not fit in the title bar.
        self.base_size = (370 if shrink else 250), 150
        self.fit_main_window()
        self.resizable(width=False, height=False)
        ico = tk.PhotoImage(file = os.path.join(ROOT, 'acorn.png'))
        self.iconphoto(True, ico)
        self.mainview = MainView(self)
        self.mainview.pack()

    def fit_main_window(self):
        width, height = self.base_size
        # Not narrower than designed, so that the title stays readable.
        width = max(width, scaling.scaled(width))
        self.geometry('{}x{}'.format(width, scaling.scaled(height)))
