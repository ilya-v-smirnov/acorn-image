"""
Proportional resizing of the windows.

One factor applies to the whole program: fonts, pictures and spacing grow and
shrink together, so the windows keep the layout they were designed with.
Dragging the border of an assay window changes the factor.
"""

import ctypes
import sys
import tkinter as tk
from tkinter import ttk, font as tkfont

MIN_FACTOR = 0.7
# Fonts that Tk widgets use unless told otherwise.
TK_FONTS = ('TkDefaultFont', 'TkTextFont', 'TkHeadingFont', 'TkMenuFont',
            'TkCaptionFont', 'TkSmallCaptionFont', 'TkIconFont',
            'TkTooltipFont', 'TkFixedFont')
# Sizes, in points, of the headings of the program.
HEADINGS = {'AcornTitleFont': 16, 'AcornDialogFont': 14, 'AcornCaptionFont': 12}

factor = 1.0
_fonts = []   # pairs of a font and its size in pixels at factor 1
_root = None


def init(root):
    """Remembers the sizes the program was designed with."""
    global _root, factor
    _root, factor = root, 1.0
    _fonts.clear()
    family = tkfont.Font(root, font=('TkDefaultFont', 12)).actual('family')
    for name, size in HEADINGS.items():
        font = tkfont.Font(root, name=name, family=family, size=size)
        _fonts.append((font, size * float(root.tk.call('tk', 'scaling'))))
        font.keep = font   # a named font is deleted with its Python object
    for name in TK_FONTS:
        font = tkfont.nametofont(name, root=root)
        size = font.cget('size')
        pixels = -size if size < 0 else size * float(root.tk.call('tk', 'scaling'))
        _fonts.append((font, pixels))


def scaled(value):
    return int(round(value * factor))


def set_factor(value):
    """Resizes everything that is open."""
    global factor
    factor = value
    for font, pixels in _fonts:
        font.configure(size=-scaled(pixels))   # negative means pixels
    line = tkfont.nametofont('TkDefaultFont', root=_root).metrics('linespace')
    ttk.Style(_root).configure('Treeview', rowheight=line + scaled(4))
    apply(_root)
    _root.fit_main_window()


def apply(widget):
    """Gives a widget and everything inside it the current size."""
    for child in widget.winfo_children():
        apply(child)
    if hasattr(widget, 'rescale'):
        widget.rescale(factor)
    manager = widget.winfo_manager()
    if manager not in ('grid', 'pack'):
        return
    info = widget.grid_info() if manager == 'grid' else widget.pack_info()
    if not hasattr(widget, 'base_padding'):
        widget.base_padding = {
            key: [int(v) for v in str(info[key]).strip("()").replace(",", " ").split()]
            for key in ('padx', 'pady')}
    padding = {key: tuple(scaled(v) for v in values) if len(values) > 1
               else scaled(values[0])
               for key, values in widget.base_padding.items()}
    getattr(widget, manager + '_configure')(**padding)


def work_area():
    """Left, top, right and bottom of the screen without the taskbar."""
    if sys.platform != 'win32':
        return 0, 0, _root.winfo_screenwidth(), _root.winfo_screenheight()
    area = (ctypes.c_long * 4)()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, area, 0)
    return tuple(area)


def _button_pressed():
    if sys.platform != 'win32':
        return False
    return ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000 != 0


class ResizableWindow:
    """
    Lets the user resize a window that fits its content. When the border is
    released, the content takes the new size and the window fits it again.
    """

    def __init__(self, window):
        self.window = window
        self.pending = None
        window.resizable(width=True, height=True)
        window.bind('<Configure>', self._changed, add='+')

    def _changed(self, event):
        if event.widget is not self.window:
            return
        if self.pending:
            self.window.after_cancel(self.pending)
        self.pending = self.window.after(250, self._fit)

    def _fit(self):
        self.pending = None
        window = self.window
        if _button_pressed():   # the border is still being dragged
            self.pending = window.after(100, self._fit)
            return
        width, height = window.winfo_width(), window.winfo_height()
        needed_w, needed_h = window.winfo_reqwidth(), window.winfo_reqheight()
        maximized = window.state() == 'zoomed'
        if not maximized and (width, height) == (needed_w, needed_h):
            return
        # The side the user changed more decides the size.
        ratios = width / needed_w, height / needed_h
        ratio = max(ratios, key=lambda r: abs(r - 1))
        # The largest content that fits the screen with borders and title bar.
        left, top, right, bottom = work_area()
        border = window.winfo_rootx() - window.winfo_x()
        title = window.winfo_rooty() - window.winfo_y()
        max_w = right - left - 2 * border
        max_h = bottom - top - title - border
        largest = factor * min(max_w / needed_w, max_h / needed_h) * 0.99
        wanted = largest if maximized else factor * ratio
        wanted = max(MIN_FACTOR, min(wanted, largest))
        if maximized:
            window.state('normal')
        if abs(wanted - factor) > 0.005:
            set_factor(wanted)
        window.geometry('')   # fit the content again
        window.update_idletasks()
        self._keep_on_screen()

    def _keep_on_screen(self):
        window = self.window
        left, top, right, bottom = work_area()
        title = window.winfo_rooty() - window.winfo_y()
        border = window.winfo_rootx() - window.winfo_x()
        x = min(window.winfo_x(), right - window.winfo_reqwidth() - 2 * border)
        y = min(window.winfo_y(), bottom - window.winfo_reqheight() - title)
        x, y = max(x, left), max(y, top)
        if (x, y) != (window.winfo_x(), window.winfo_y()):
            window.geometry('+{}+{}'.format(x, y))
