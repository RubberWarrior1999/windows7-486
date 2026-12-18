"""Thin GUI around the same command-line engine; runs one build at a time."""
from pathlib import Path
import json
import queue
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox


def run_build(app, profile, options, emit):
    """Use the bundled interpreter in this process; no external python.exe."""
    from .engine import Builder
    return Builder(app, profile, options['source'], options['assets'], options['wimlib'],
                   options['work'], options['output'], log=emit).run()


def start(app, defaults=None, probe=None):
    defaults=defaults or {}
    window=tk.Tk()
    if probe is not None:window.withdraw()
    window.title('Legacy ISO Builder — Vista / Windows 7')
    window.geometry('860x620')
    values={}
    frame=ttk.Frame(window,padding=12);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Vista / Windows 7 — HOT-433A — GRUB + PIT + CX8 + Pentium OverDrive').grid(row=0,column=0,columnspan=3,sticky='w')
    profiles={}
    for filename in ('windows7','vista'):
        row=json.loads((app/'profiles'/(filename+'.json')).read_text(encoding='utf-8'))
        profiles[row['display_name']]=(filename,row)
    bundled=(app/'assets').is_dir() and (app/'tools/wimlib/wimlib-imagex.exe').is_file()
    current=next(name for name,(key,_) in profiles.items() if key==(defaults.get('profile')or'windows7'))
    profile_var=tk.StringVar(value=current)
    selector=None
    if not bundled:
        ttk.Label(frame,text='Sistema destino').grid(row=1,column=0,sticky='w')
        selector=ttk.Combobox(frame,textvariable=profile_var,values=list(profiles),state='readonly')
        selector.grid(row=1,column=1,sticky='ew',padx=6,pady=8)
    else:
        ttk.Label(frame,text='Sistema y parche: detección automática desde la ISO original').grid(row=1,column=0,columnspan=2,sticky='w',pady=8)
    status=ttk.Label(frame,text='');status.grid(row=1,column=2)
    fields=[('source','ISO original','file')]
    if not bundled:
        fields.extend([('assets','Recursos GRUB y auxiliares','directory'),('wimlib','wimlib-imagex.exe','file')])
        fields.extend([('work','Carpeta de trabajo nueva','new-directory'),('output','ISO de salida nueva','save')])
    inputs=[]
    def browse(key,kind):
        if kind=='directory':path=filedialog.askdirectory()
        elif kind=='new-directory':
            parent=filedialog.askdirectory(title='Elegir carpeta padre; se añadirá legacy-build')
            path=str(Path(parent)/'legacy-build') if parent else ''
        elif kind=='save':path=filedialog.asksaveasfilename(defaultextension='.iso',filetypes=[('ISO','*.iso')])
        else:path=filedialog.askopenfilename(filetypes=[('ISO original','*.iso'),('Todos los archivos','*.*')])
        if path:values[key].set(path)
    for row,(key,label,kind) in enumerate(fields,2):
        ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=4)
        initial=defaults.get(key.replace('-','_'))
        values[key]=tk.StringVar(value=str(initial) if initial else '')
        entry=ttk.Entry(frame,textvariable=values[key]);entry.grid(row=row,column=1,sticky='ew',padx=6)
        choose=ttk.Button(frame,text='Elegir…',command=lambda k=key,t=kind:browse(k,t));choose.grid(row=row,column=2)
        inputs.extend([entry,choose])
    if bundled:
        ttk.Label(frame,text='La ISO y los registros se guardarán en Descargas / Legacy ISO Builder, en una carpeta nueva.').grid(row=4,column=0,columnspan=3,sticky='w',pady=8)
    log=tk.Text(frame,wrap='word',state='disabled',height=17)
    log.grid(row=9,column=0,columnspan=3,sticky='nsew',pady=10)
    events=queue.Queue();running=[False];result_folder=[None]
    def worker(selected,options):
        try:
            emit=lambda text:events.put(str(text)+'\n')
            if bundled:
                from .automatic import run
                result=run(app,options['source'],defaults.get('results_root'),emit,
                           lambda plan:events.put(('plan',plan)))
            else:
                result=run_build(app, selected, options, emit)
            events.put(('done',0,result))
        except Exception as error:events.put(str(error)+'\n');events.put(('done',1))
    def build():
        if running[0]:return
        selected,info=profiles[profile_var.get()]
        if info['status']!='buildable':messagebox.showerror('Perfil pendiente',info.get('reason','Este perfil no está listo.'));return
        options={'assets':str(app/'assets'),'wimlib':str(app/'tools/wimlib/wimlib-imagex.exe')}
        for key,_,_ in fields:
            value=values[key].get().strip()
            if not value:messagebox.showerror('Falta una ruta','Completa los campos obligatorios.');return
            options[key]=value
        running[0]=True;button.configure(state='disabled')
        if selector is not None:selector.configure(state='disabled')
        for widget in inputs:widget.configure(state='disabled')
        threading.Thread(target=worker,args=(selected,options),daemon=True).start()
    button=ttk.Button(frame,text='Generar ISO',command=build)
    button.grid(row=8,column=0,columnspan=3,pady=8)
    def open_result():
        if result_folder[0]:os.startfile(result_folder[0])
    open_button=ttk.Button(frame,text='Abrir resultados',command=open_result,state='disabled')
    open_button.grid(row=7,column=0,columnspan=3,pady=4)
    def selected_profile(*_):
        ready=profiles[profile_var.get()][1]['status']=='buildable'
        status.configure(text='Experimental' if ready else 'Pendiente')
        if not running[0]:button.configure(state='normal' if ready else 'disabled')
    if selector is not None:selector.bind('<<ComboboxSelected>>',selected_profile)
    selected_profile()
    def pump():
        while True:
            try:item=events.get_nowait()
            except queue.Empty:break
            if isinstance(item,tuple):
                if item[0]=='plan':
                    result_folder[0]=item[1]['folder'];open_button.configure(state='normal')
                    status.configure(text=item[1]['profile']);continue
                running[0]=False
                if selector is not None:selector.configure(state='readonly')
                for widget in inputs:widget.configure(state='normal')
                selected_profile()
                item=('ISO terminada: '+str(item[2]['iso']['path'])+'\n') if item[1]==0 else 'Construcción detenida; los archivos y logs se conservaron.\n'
            log.configure(state='normal');log.insert('end',item);log.see('end');log.configure(state='disabled')
        window.after(150,pump)
    def close():
        if running[0]:messagebox.showinfo('Construcción activa','Espera a que termine; conserva esta ventana para ver el resultado.');return
        window.destroy()
    frame.columnconfigure(1,weight=1);frame.rowconfigure(9,weight=1)
    if probe is not None:
        def inspect():
            try:probe({'window':window,'profiles':profiles,'values':values,'selector':selector,'button':button,'bundled':bundled,'open_results':open_button})
            finally:window.destroy()
        window.after(0,inspect)
    window.protocol('WM_DELETE_WINDOW',close);pump();window.mainloop()
