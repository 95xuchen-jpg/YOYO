"""Tk desktop UI. Keeps all game operations in the existing guarded worker."""
import os
import queue
import threading
import time
from pathlib import Path

from duo_ui_config import AUTHOR, PRODUCT, VERSION, load_config, save_config, move_task, strict_config, progress_summary
from duo_vision import DUNGEONS


def launch(play,Provider,*,smoke=False):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from dpi_awareness import enable_per_monitor_dpi

    enable_per_monitor_dpi()
    config_path=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'YOYO_DuoDungeon'/'settings.json'
    config=load_config(config_path)
    root=tk.Tk()
    root.title(f'{PRODUCT} V{VERSION} | 作者：{AUTHOR}')
    root.geometry(f"{min(810,root.winfo_screenwidth()-40)}x{min(680,root.winfo_screenheight()-80)}")
    root.minsize(560,420)
    root.columnconfigure(0,weight=1)
    root.rowconfigure(1,weight=1)
    header=ttk.Frame(root,padding=(14,10))
    header.grid(row=0,column=0,sticky='ew')
    header.columnconfigure(0,weight=1)
    ttk.Label(header,text=PRODUCT,font=('Microsoft YaHei UI',15,'bold')).grid(row=0,column=0,sticky='w')
    ttk.Label(header,text=f'V{VERSION} · Windows x64 · 作者：{AUTHOR}').grid(row=1,column=0,sticky='w')
    ttk.Label(header,text='零扫荡券模式 | 全部战斗由游戏内置AI执行').grid(row=2,column=0,sticky='w')

    tabs=ttk.Notebook(root)
    tabs.grid(row=1,column=0,sticky='nsew',padx=12,pady=(0,8))
    task=ttk.Frame(tabs,padding=10)
    logs=ttk.Frame(tabs,padding=8)
    settings=ttk.Frame(tabs,padding=10)
    tabs.add(task,text='副本任务')
    tabs.add(logs,text='运行日志')
    tabs.add(settings,text='运行设置')
    task.columnconfigure(0,weight=1)
    task.rowconfigure(1,weight=1)
    windows={}
    selectors=[]
    filter_text=tk.StringVar(value=config['title_filter'])
    bind=ttk.LabelFrame(task,text='双账号窗口绑定',padding=8)
    bind.grid(row=0,column=0,sticky='ew')
    bind.columnconfigure(1,weight=1)
    ttk.Label(bind,text='标题筛选').grid(row=0,column=0,sticky='w')
    ttk.Entry(bind,textvariable=filter_text).grid(row=0,column=1,sticky='ew',padx=5)
    for i,label in enumerate(('主账号（建房）','副账号（搜房）'),1):
        ttk.Label(bind,text=label).grid(row=i,column=0,sticky='w')
        cb=ttk.Combobox(bind,state='readonly',width=45)
        cb.grid(row=i,column=1,columnspan=2,sticky='ew',padx=5,pady=3)
        selectors.append(cb)
    def refresh():
        if running[0]:
            return
        old=[cb.get() for cb in selectors]
        try:
            p=Provider()
            windows.clear()
            for w in p.discover(filter_text.get().strip()):
                if p.bind(w.hwnd)!=w:
                    continue
                r=p.client_rect(w.hwnd)
                if r and r.height>=300:
                    windows[f'{w.title} | {r.width}×{r.height} | PID {w.pid} | #{w.hwnd}']=w
            for cb,value in zip(selectors,old):
                cb.configure(values=list(windows))
                cb.set(value if value in windows else '')
            status.set(f'发现 {len(windows)} 个窗口，请分别确认主号和副号。')
        except Exception as exc:
            messagebox.showerror('窗口查找失败',str(exc))
    refresh_button=ttk.Button(bind,text='查找窗口',command=refresh)
    refresh_button.grid(row=0,column=2)

    selected=list(config['dungeons'])
    flags={}
    choices=ttk.LabelFrame(task,text='副本选择及执行顺序',padding=8)
    choices.grid(row=1,column=0,sticky='nsew',pady=8)
    choices.columnconfigure(1,weight=1)
    choices.rowconfigure(0,weight=1)
    left=ttk.Frame(choices)
    left.grid(row=0,column=0,sticky='nw')
    right=ttk.Frame(choices)
    right.grid(row=0,column=1,sticky='nsew',padx=(12,0))
    right.columnconfigure(0,weight=1)
    right.rowconfigure(1,weight=1)
    ttk.Label(right,text='执行顺序').grid(row=0,column=0,sticky='w')
    listing=tk.Listbox(right,height=7,exportselection=False)
    listing.grid(row=1,column=0,columnspan=2,sticky='nsew')
    rounds=tk.StringVar(value=str(config['rounds']))
    plan_text=tk.StringVar()
    def update_queue(index=None):
        listing.delete(0,tk.END)
        for n,name in enumerate(selected,1):
            listing.insert(tk.END,f'{n:02d}  {name}')
        if index is not None and 0<=index<len(selected):
            listing.selection_set(index)
            listing.see(index)
        try:
            count=int(rounds.get())
        except ValueError:
            count=0
        plan_text.set(f'计划：{len(selected)} 个副本 × {count} 轮 = {len(selected)*max(0,count)} 场')
    def toggle(name):
        if flags[name].get() and name not in selected:
            selected.append(name)
        elif not flags[name].get() and name in selected:
            selected.remove(name)
        update_queue()
    def select_all(value):
        selected[:]=list(DUNGEONS) if value else []
        for flag in flags.values():
            flag.set(value)
        update_queue()
    for n,name in enumerate(DUNGEONS):
        flag=tk.BooleanVar(value=name in selected)
        flags[name]=flag
        ttk.Checkbutton(left,text=name,variable=flag,command=lambda name=name:toggle(name)).grid(row=n//2,column=n%2,sticky='w',padx=3,pady=3)
    ttk.Button(left,text='全选',command=lambda:select_all(True)).grid(row=6,column=0,sticky='ew',pady=6)
    ttk.Button(left,text='清空',command=lambda:select_all(False)).grid(row=6,column=1,sticky='ew',pady=6)
    def reorder(delta):
        idx=listing.curselection()
        if idx:
            order,new=move_task(selected,idx[0],delta)
            selected[:]=order
            update_queue(new)
    ttk.Button(right,text='上移',command=lambda:reorder(-1)).grid(row=2,column=0,sticky='ew',pady=4)
    ttk.Button(right,text='下移',command=lambda:reorder(1)).grid(row=2,column=1,sticky='ew',pady=4)
    options=ttk.Frame(task)
    options.grid(row=2,column=0,sticky='ew')
    ttk.Label(options,text='执行轮数').pack(side='left')
    ttk.Spinbox(options,from_=1,to=99,textvariable=rounds,width=7).pack(side='left',padx=8)
    ttk.Label(options,textvariable=plan_text).pack(side='left',padx=8)
    rounds.trace_add('write',lambda *_:update_queue())
    update_queue()

    logs.rowconfigure(0,weight=1)
    logs.columnconfigure(0,weight=1)
    output=tk.Text(logs,state='disabled',wrap='word',height=14,font=('Consolas',10))
    output.grid(row=0,column=0,sticky='nsew')
    scroll=ttk.Scrollbar(logs,command=output.yview)
    scroll.grid(row=0,column=1,sticky='ns')
    output.configure(yscrollcommand=scroll.set)
    def append_log(text):
        output.configure(state='normal')
        output.insert(tk.END,text+'\n')
        lines=int(output.index('end-1c').split('.')[0])
        if lines>1000:
            output.delete('1.0',f'{lines-900}.0')
        output.see(tk.END)
        output.configure(state='disabled')
    def open_logs():
        folder=Path.home()/'YOYO_Logs'
        folder.mkdir(parents=True,exist_ok=True)
        os.startfile(folder)
    ttk.Button(logs,text='打开本地日志及故障截图',command=open_logs).grid(row=1,column=0,sticky='w',pady=6)
    for n,text in enumerate(('禁止扫荡：固定启用，不提供扫荡操作。',
                              '独立分辨率和DPI：自动检测，无法确认则安全等待。',
                              '房间：主号建公开房，副号核对房主与副本后加入。',
                              '异常：只恢复未发送输入的动作；未知状态保留证据并停止。',
                              '请在两端游戏中预先开启自动战斗。',
                              '断点文件仅供人工核对剩余次数，不自动重入。')):
        ttk.Label(settings,text=text,wraplength=580).grid(row=n,column=0,sticky='w',pady=5)
    def save():
        try:
            save_config(config_path,strict_config(selected,int(rounds.get()),filter_text.get()))
            status.set('已保存任务偏好；不保存窗口身份。')
            return True
        except (ValueError,OSError) as exc:
            messagebox.showerror('保存设置',str(exc))
            return False
    save_button=ttk.Button(settings,text='保存任务配置',command=save)
    save_button.grid(row=7,column=0,sticky='w',pady=8)

    footer=ttk.Frame(root,padding=(12,0,12,10))
    footer.grid(row=2,column=0,sticky='ew')
    footer.columnconfigure(0,weight=1)
    status=tk.StringVar(value='请绑定两个独立游戏窗口')
    queue_status=tk.StringVar(value='尚未运行')
    progress=ttk.Progressbar(footer,mode='determinate')
    progress.grid(row=0,column=0,columnspan=3,sticky='ew',pady=4)
    ttk.Label(footer,textvariable=queue_status).grid(row=1,column=0,columnspan=3,sticky='w')
    ttk.Label(footer,textvariable=status,wraplength=650).grid(row=2,column=0,columnspan=3,sticky='w',pady=4)
    stop=threading.Event()
    running=[False]
    closing=[False]
    messages=queue.Queue()
    locked_widgets={}
    def set_task_locked(value):
        def visit(widget):
            for child in widget.winfo_children():
                if isinstance(child,(ttk.Button,ttk.Entry,ttk.Combobox,ttk.Checkbutton,ttk.Spinbox,tk.Listbox)):
                    if value:
                        locked_widgets[child]=child.cget('state')
                        child.configure(state='disabled')
                visit(child)
        if value:
            visit(task)
            save_button.configure(state='disabled')
        else:
            for widget,state in locked_widgets.items():
                widget.configure(state=state)
            locked_widgets.clear()
            save_button.configure(state='normal')
    def worker(names,count,pair):
        try:
            time.sleep(.35)
            result=play(names,count,pair,stop,lambda line:messages.put(('log',line)),
                        on_status=lambda event:messages.put(('progress',event)))
            final={'queue_complete':'队列全部确认结算返回。',
                   'queue_finished_with_skips':'队列结束，含跳过项，请核对日志。',
                   'stopped':'队列已停止，未确认项目不计入完成。'}.get(result,str(result))
        except Exception as exc:
            final='运行停止：'+str(exc)
        messages.put(('done',final))
    def poll():
        for _ in range(200):
            try:
                kind,value=messages.get_nowait()
            except queue.Empty:
                break
            if kind=='log':
                append_log(value)
                status.set(value)
            elif kind=='progress':
                progress.configure(maximum=max(1,value['total']),value=value['completed']+value['skipped'])
                queue_status.set(progress_summary(value))
                root.title(f'YOYO · {value["completed"]}/{value["total"]} 完成 · {value["skipped"]} 跳过 · 作者：{AUTHOR}')
            elif kind=='done':
                running[0]=False
                append_log(value)
                status.set(value)
                start_button.configure(state='normal')
                stop_button.configure(state='disabled')
                set_task_locked(False)
                root.title(f'{PRODUCT} V{VERSION} | 作者：{AUTHOR}')
                if closing[0]:
                    root.destroy()
                    return
                root.deiconify()
                break
        root.after(100,poll)
    def start():
        if running[0]:
            return
        pair=[windows.get(cb.get()) for cb in selectors]
        if not all(pair) or pair[0].pid==pair[1].pid or pair[0].hwnd==pair[1].hwnd:
            messagebox.showinfo('绑定窗口','请分别选择两个独立游戏进程。')
            return
        try:
            count=int(rounds.get())
        except ValueError:
            count=0
        if not selected or not 1<=count<=99:
            messagebox.showinfo('任务队列','请选择至少一个副本，轮数为1～99。')
            return
        if not messagebox.askokcancel('确认开始','请确认两端已开启游戏内自动战斗。运行期间助手最小化，F8停止。'):
            return
        if not save():
            return
        names=tuple(selected)
        running[0]=True
        stop.clear()
        progress.configure(maximum=len(names)*count,value=0)
        start_button.configure(state='disabled')
        stop_button.configure(state='normal')
        set_task_locked(True)
        queue_status.set(f'已完成 0/{len(names)*count} · 跳过 0 · 未处理或未确认 {len(names)*count}')
        root.iconify()
        threading.Thread(target=worker,args=(names,count,tuple(pair)),daemon=False).start()
    def close():
        if running[0]:
            closing[0]=True
            stop.set()
            status.set('正在安全停止，等待输入释放。')
        else:
            root.destroy()
    start_button=ttk.Button(footer,text='开始任务',command=start)
    start_button.grid(row=3,column=1,padx=4,sticky='ew')
    stop_button=ttk.Button(footer,text='停止 F8',command=stop.set,state='disabled')
    stop_button.grid(row=3,column=2,padx=4,sticky='ew')
    ttk.Label(footer,text=f'作者：{AUTHOR}').grid(row=3,column=0,sticky='w')
    root.protocol('WM_DELETE_WINDOW',close)
    if smoke:
        root.withdraw()
        root.update_idletasks()
        assert len(selectors)==2 and len(flags)==10
        assert AUTHOR in root.title()
        set_task_locked(True)
        assert all(str(cb.cget('state'))=='disabled' for cb in selectors)
        set_task_locked(False)
        assert all(str(cb.cget('state'))=='readonly' for cb in selectors)
        root.destroy()
        return
    root.after(100,poll)
    root.mainloop()
