
import os
from .accessory_functions import backend_switcher, dict_identical
from .views import TableView
from .accessory_functions import save_csv
from tkinter import filedialog
import tkinter.messagebox as tkmessagebox
from .views_additional_properties import AdditionalPropertis

class CommonButtonCommands:
    """
    Adds basic functionality to the buttons of ButtonPanel.
    """

    def __init__(self):
        self.image = None
        self.result = []
        self.draw_progress = False
        self.errors = []

    def _select_image(self, img_path, FUN):
        if img_path:
            self.image = FUN(img_path)
            file_name = self.get_input().get('file')
            index = self.file_manager.images.index(file_name)
            self.file_manager.image_index = index
            self.set_image(self.image.get_PILimg())
            return True
        else:
            return False

    def _apply(self):
        succeeded = False
        try:
            self._sub_apply()
            succeeded = True
        except Exception as e:
            # Nothing of the previous image may be taken for this one.
            self.image = None
            self.image_row.set_default_images()
            self.image_row.configure_subtitles(['', '', ''])
            if self.draw_progress:
                # Reported after the last image, so that the others are done.
                self.errors.append('{}: {}'.format(self.get_file_name(), e))
            else:
                if hasattr(self, 'wait_window'):
                    self.destroy_wait_window()
                tkmessagebox.showerror('Error!', str(e), parent=self)
                self.grab_set()
        finally:
            n_files = len(self.file_manager.images)
            im_index = self.file_manager.image_index
            if n_files > 1:
                if im_index > 0:
                    self.activate_previous()
                else:
                    self.deactivate_previous()
                if im_index + 1 == n_files:
                    self.deactivate_next()
                else:
                    self.activate_next()
            if succeeded:
                self.activate_view_images()
                self.activate_add_to_report()
            else:
                self.deactivate_view_images()
                self.deactivate_add_to_report()

    def _next(self):
        self.next_file()
        self._apply()

    def _previous(self):
        self.previous_file()
        self._apply()
        
    def _image_saver(self):
        save = self.get_save_images_status()
        if save:
            basename = os.path.basename(self.get_file_name(with_ext=False))
            self.image.save_final_image(folder=self.get_path_wd(),
                                prefix='',
                                basename=basename,
                                suffix=self.img_filename_suffix,
                                ext='jpg')

        
    def _add_to_report(self):
        if self.image:
            filename = {'file': self.image.get_image_path()}
            arguments = self.image.called_with()
            report_stat = self.image.get_report_stat()
            row = {**filename,
                   **arguments,
                   **report_stat}
            if len(self.result) == 0:
                self.result.append(row)
                self._image_saver()
            if not dict_identical(row, self.result[-1]):
                self.result.append(row)
                self._image_saver()
            self.activate_report_buttons()
            self.deactivate_add_to_report()
    
    def _apply_all(self):
        self.file_manager.set_first_image()
        self.n_files = len(self.file_manager.images)
        if self.n_files > 0:
            self.draw_progress = True
            self.errors = []
            self.progress_widget()
            try:
                for _ in range(self.n_files):
                    self._apply()
                    self._add_to_report()
                    self.update_progressbar()
                    self.next_file()
            finally:
                self.destroy_progressbar()
                self.draw_progress = False
            self.grab_set()
            if self.errors:
                tkmessagebox.showerror('Error!', '\n'.join(self.errors[:10]),
                                       parent=self)
   
    def _clear_report(self):
        self.result.clear()
        self.set_default_images()
        self.deactivate_report_buttons()
        self.deactivate_view_images()
    
    @backend_switcher
    def _view_images(self):
        if not self.image is None:
            self.image.view_images()
    
    def _view_report(self):
        if len(self.result) > 0:
            TableView(self, self.result)

    def _save_report(self,
                     fieldnames=None,
                     title=None, fileName='report',
                     dirName=None, fileExt='.csv'):
        if len(self.result) > 0:
            fileTypes = [('csv files', '.csv'), ('all files', '.*')]
            options = {'parent': self,
                       'defaultextension': fileExt,
                       'filetypes': fileTypes,
                       'initialdir': dirName,
                       'initialfile': fileName,
                       'title': title}
            csv_name = filedialog.asksaveasfilename(**options)
            if fieldnames is None:
                fieldnames = self.result[0].keys()
            if csv_name != '':
                try:
                    save_csv(self.result, fieldnames, csv_name)
                except OSError as e:
                    tkmessagebox.showerror('Error!', str(e), parent=self)

    def _add_prop(self):
        inp = self.get_input()
        props = ['border_size', 'border_color']
        props_dict = dict()
        for pr in props:
            props_dict[pr] = inp.get(pr)
        # Show the width in use, so that OK alone changes nothing.
        props_dict['border_size'] = (props_dict['border_size']
                                     or self.default_border_size)
        self.add_prop = AdditionalPropertis(self, **props_dict)