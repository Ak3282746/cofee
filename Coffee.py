from __future__ import annotations
import enum
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, field
from typing import Dict, Optional

# =============================== CORE LOGIC ===============================
class State(enum.Enum):
    WELCOME = "WELCOME"
    ORDER_PROMPT = "ORDER_PROMPT"
    ORDER_TYPE = "ORDER_TYPE"
    SELECT_BASE = "SELECT_BASE"
    CUSTOMIZE = "CUSTOMIZE"
    REVIEW = "REVIEW"
    PREPARING = "PREPARING"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"

@dataclass
class Order:
    order_type: str = "Takeaway"   # Takeaway or Dine-in
    base: Optional[str] = None
    size: str = "M"                # S, M, L
    milk: str = "Dairy"            # None, Dairy, Oat, Almond
    sugar: int = 0                 # 0..3 tsp
    strength: int = 2              # 1..3
    extras: Dict[str, bool] = field(default_factory=lambda: {
        "Extra shot": False,
        "Vanilla": False,
        "Caramel": False,
        "Hazelnut": False,
    })

class CoffeeMachineCore:
    def __init__(self):
        # base prices in cents
        self.menu = {
            "Espresso": 150,
            "Americano": 180,
            "Latte": 250,
            "Cappuccino": 230,
            "Mocha": 280,
        }
        # small-size base recipes
        self.recipes = {
            "Espresso":   {"water": 30,  "beans": 8,  "milk": 0},
            "Americano":  {"water": 120, "beans": 8,  "milk": 0},
            "Latte":      {"water": 40,  "beans": 8,  "milk": 120},
            "Cappuccino": {"water": 40,  "beans": 8,  "milk": 90},
            "Mocha":      {"water": 40,  "beans": 8,  "milk": 110},
        }
        self.inventory = {"water": 2000, "beans": 300, "milk": 1500}
        # pricing pieces
        self.size_price = {"S": 0, "M": 30, "L": 60}
        self.milk_price = {"None": 0, "Dairy": 0, "Oat": 20, "Almond": 20}
        self.extras_price = {"Extra shot": 70, "Vanilla": 40, "Caramel": 40, "Hazelnut": 40}
        self.size_factor = {"S": 1.0, "M": 1.3, "L": 1.6}
        self.state: State = State.WELCOME
        self.order = Order()

    # ---------- helpers ----------
    def _has_ingredients(self, recipe: Dict[str, int]) -> bool:
        return all(self.inventory[k] >= int(v) for k, v in recipe.items())

    def compute_recipe(self, order: Order) -> Dict[str, int]:
        base = self.recipes[order.base]
        f = self.size_factor[order.size]
        strength_f = {1: 0.8, 2: 1.0, 3: 1.3}[order.strength]
        beans = base["beans"] * strength_f + (8 if order.extras.get("Extra shot") else 0)
        recipe = {
            "water": int(round(base["water"] * f)),
            "beans": int(round(beans)),
            "milk": int(round(base["milk"] * f if order.milk != "None" else 0)),
        }
        return recipe

    def compute_price(self, order: Order) -> int:
        if not order.base:
            return 0
        price = self.menu[order.base]
        price += self.size_price[order.size]
        price += self.milk_price[order.milk]
        for k, v in order.extras.items():
            if v:
                price += self.extras_price[k]
        return price

    def _consume(self, recipe: Dict[str, int]):
        for k, v in recipe.items():
            self.inventory[k] -= v

    def _enforce_oos(self):
        if any(v <= 0 for v in self.inventory.values()):
            self.state = State.OUT_OF_SERVICE

    # ---------- public API ----------
    def set_oos(self, value: bool):
        self.state = State.OUT_OF_SERVICE if value else State.WELCOME

    def restock(self, water=1200, beans=200, milk=1000):
        self.inventory["water"] += water
        self.inventory["beans"] += beans
        self.inventory["milk"] += milk
        if self.state == State.OUT_OF_SERVICE:
            self.state = State.WELCOME

    def reset_order(self):
        self.order = Order()
        if self.state != State.OUT_OF_SERVICE:
            self.state = State.WELCOME

    def start_order(self):
        if self.state == State.OUT_OF_SERVICE:
            return "Out of service."
        self.state = State.ORDER_PROMPT
        return "Ready to take your order?"

    def proceed_to_type(self):
        self.state = State.ORDER_TYPE
        return "Takeaway or Dine-in?"

    def set_order_type(self, mode: str):
        self.order.order_type = mode
        self.state = State.SELECT_BASE
        return f"{mode} selected. Choose your coffee."

    def select_base(self, name: str):
        if name not in self.menu:
            return "Unknown drink."
        self.order.base = name
        self.state = State.CUSTOMIZE
        return f"Customise your {name}."

    def set_customise(self, **kwargs):
        for k, v in kwargs.items():
            if k == "extras" and isinstance(v, dict):
                self.order.extras.update(v)
            elif hasattr(self.order, k):
                setattr(self.order, k, v)
        return "Updated."

    def ready_for_review(self) -> str:
        # check ingredients for chosen configuration
        recipe = self.compute_recipe(self.order)
        if not self._has_ingredients(recipe):
            return "Not enough ingredients for this configuration. Please adjust."
        self.state = State.REVIEW
        return "Review your order."

    def confirm_prepare(self):
        # move to preparing
        recipe = self.compute_recipe(self.order)
        if not self._has_ingredients(recipe):
            return False, "Ingredients ran out. Please edit.", 0
        self.state = State.PREPARING
        return True, "Preparing your drink...", 0

    def finish_prepare(self):
        # consume and reset
        recipe = self.compute_recipe(self.order)
        if not self._has_ingredients(recipe):
            msg = "We just ran out of ingredients. Sorry!"
            self.reset_order()
            return False, msg
        self._consume(recipe)
        drink = self.order.base
        self.reset_order()
        self._enforce_oos()
        return True, f"Enjoy your {drink}!"

# =============================== UI (Tkinter) ===============================
THEMES = {
    "light": {"bg":"#f7f7fb","fg":"#111827","panel":"#ffffff","accent":"#3b82f6","subtle":"#e5e7eb","good":"#10b981","warn":"#ef4444"},
    "dark":  {"bg":"#0f172a","fg":"#e5e7eb","panel":"#111827","accent":"#60a5fa","subtle":"#1f2937","good":"#34d399","warn":"#f87171"},
}

class WizardApp(tk.Tk):
    def __init__(self, core: CoffeeMachineCore):
        super().__init__()
        self.title("Coffee Vending Machine ☕")
        self.geometry("980x680")
        self.resizable(False, False)
        self.core = core
        self.theme = "dark"
        self._style()
        self._build()
        self.show_frame("welcome")

    # --------------------- theming ---------------------
    def _style(self):
        self.style = ttk.Style(self)
        try: self.style.theme_use("clam")
        except tk.TclError: pass
        self.apply_theme(self.theme)

    def apply_theme(self, name):
        t = THEMES[name]
        self.configure(bg=t["bg"]) 
        self.style.configure("TFrame", background=t["bg"]) 
        self.style.configure("TLabelframe", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TLabelframe.Label", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TLabel", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TButton", padding=10)
        self.style.configure("Primary.TButton", foreground="#fff", background=t["accent"])
        self.style.map("Primary.TButton", background=[("active", t["accent"])])
        self.style.configure("Price.TLabel", font=("Segoe UI", 16, "bold"))
        self.style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        self.style.configure("Sub.TLabel", font=("Segoe UI", 12))
        self.style.configure("Warn.TLabel", foreground=t["warn"]) 
        self.style.configure("Good.TLabel", foreground=t["good"]) 
        self.style.configure("Mono.TLabel", font=("Consolas", 11))
        self.style.configure("TProgressbar", troughcolor=t["subtle"], background=t["accent"])

    # --------------------- frames ---------------------
    def _build(self):
        # header
        head = ttk.Frame(self, padding=12)
        head.pack(fill="x")
        ttk.Label(head, text="Coffee Vending Machine", style="Title.TLabel").pack(side="left")
        ttk.Button(head, text="Toggle Theme", command=self._toggle_theme).pack(side="right")

        # container for wizard frames
        self.container = ttk.Frame(self, padding=12)
        self.container.pack(fill="both", expand=True)
        self.frames: Dict[str, ttk.Frame] = {}

        self._build_welcome()
        self._build_order_prompt()
        self._build_order_type()
        self._build_select()
        self._build_customize()
        self._build_review()
        self._build_preparing()

        # footer status
        self.status = tk.StringVar(value="Shortcuts: N next • B back • C cancel • R restock • O OOS")
        bar = ttk.Frame(self, padding=(12,0,12,12))
        bar.pack(fill="x")
        ttk.Label(bar, textvariable=self.status, style="Sub.TLabel").pack(anchor="w")

        # keybinds
        self.bind("<KeyPress-n>", lambda e: self._next())
        self.bind("<KeyPress-b>", lambda e: self._back())
        self.bind("<KeyPress-c>", lambda e: self._cancel())
        self.bind("<KeyPress-o>", lambda e: self._toggle_oos())
        self.bind("<KeyPress-r>", lambda e: self._restock())

    def show_frame(self, key: str):
        for f in self.frames.values():
            f.pack_forget()
        self.frames[key].pack(fill="both", expand=True)

    # --------------------- WELCOME ---------------------
    def _build_welcome(self):
        f = ttk.Frame(self.container)
        self.frames["welcome"] = f
        ttk.Label(f, text="Welcome!", style="Title.TLabel").pack(pady=(40,10))
        ttk.Label(f, text="Press Start to begin your order.", style="Sub.TLabel").pack(pady=(0,20))
        ttk.Button(f, text="Start Order", style="Primary.TButton", command=self._start).pack()
        # maintenance
        tools = ttk.Frame(f, padding=20)
        tools.pack(side="bottom", pady=10)
        ttk.Button(tools, text="Restock", command=self._restock).pack(side="left", padx=6)
        self.oos_btn = ttk.Button(tools, text="Set Out-of-Service", command=self._toggle_oos)
        self.oos_btn.pack(side="left", padx=6)
        # inventory
        self.inv_var = tk.StringVar()
        ttk.Label(f, textvariable=self.inv_var, style="Mono.TLabel").pack(side="bottom", pady=5)
        self._refresh_inventory()

    def _start(self):
        self.status.set(self.core.start_order())
        self.show_frame("order_prompt")

    # --------------------- ORDER PROMPT ---------------------
    def _build_order_prompt(self):
        f = ttk.Frame(self.container)
        self.frames["order_prompt"] = f
        ttk.Label(f, text="Ready to place your order?", style="Title.TLabel").pack(pady=(40,10))
        ttk.Label(f, text="Tap Continue to proceed.", style="Sub.TLabel").pack(pady=(0,20))
        nav = ttk.Frame(f)
        nav.pack()
        ttk.Button(nav, text="Back", command=self._back).pack(side="left", padx=6)
        ttk.Button(nav, text="Continue", style="Primary.TButton", command=self._to_type).pack(side="left", padx=6)

    def _to_type(self):
        self.status.set(self.core.proceed_to_type())
        self.show_frame("order_type")

    # --------------------- ORDER TYPE ---------------------
    def _build_order_type(self):
        f = ttk.Frame(self.container)
        self.frames["order_type"] = f
        ttk.Label(f, text="Takeaway or Dine-in?", style="Title.TLabel").pack(pady=(20,10))
        btns = ttk.Frame(f)
        btns.pack(pady=10)
        ttk.Button(btns, text="Takeaway", width=20, style="Primary.TButton", command=lambda: self._choose_type("Takeaway")).pack(side="left", padx=10)
        ttk.Button(btns, text="Dine-in", width=20, command=lambda: self._choose_type("Dine-in")).pack(side="left", padx=10)
        ttk.Button(f, text="Back", command=self._back).pack(pady=10)

    def _choose_type(self, mode: str):
        msg = self.core.set_order_type(mode)
        self.status.set(msg)
        self.show_frame("select")

    # --------------------- SELECT BASE ---------------------
    def _build_select(self):
        f = ttk.Frame(self.container)
        self.frames["select"] = f
        ttk.Label(f, text="Choose your coffee", style="Title.TLabel").pack(anchor="w")
        grid = ttk.Frame(f)
        grid.pack(fill="both", expand=True, pady=10)
        icons = {"Espresso":"☕", "Americano":"🫗", "Latte":"🥛", "Cappuccino":"🧋", "Mocha":"🍫"}
        self.base_buttons = {}
        for i, (name, price) in enumerate(self.core.menu.items()):
            r, c = divmod(i, 3)
            txt = f"{icons.get(name,'☕')}  {name}\n£{price/100:.2f}"
            b = ttk.Button(grid, text=txt, width=22, command=lambda n=name: self._choose_base(n))
            b.grid(row=r, column=c, padx=8, pady=8, ipadx=6, ipady=10, sticky="nsew")
            self.base_buttons[name] = b
        for r in range(2): grid.grid_rowconfigure(r, weight=1)
        for c in range(3): grid.grid_columnconfigure(c, weight=1)

        ttk.Button(f, text="Back", command=self._back).pack(anchor="w")

    def _choose_base(self, name):
        msg = self.core.select_base(name)
        self.status.set(msg)
        self.show_frame("customize")
        self._update_price()

    # --------------------- CUSTOMIZE ---------------------
    def _build_customize(self):
        f = ttk.Frame(self.container)
        self.frames["customize"] = f
        ttk.Label(f, text="Customise your drink", style="Title.TLabel").pack(anchor="w")
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True, pady=10)

        # Size
        size_box = ttk.Labelframe(body, text="Size")
        size_box.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        self.size_var = tk.StringVar(value="M")
        for i, s in enumerate(["S","M","L"]):
            ttk.Radiobutton(size_box, text=f"{s}", value=s, variable=self.size_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Milk
        milk_box = ttk.Labelframe(body, text="Milk")
        milk_box.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.milk_var = tk.StringVar(value="Dairy")
        for i, m in enumerate(["None","Dairy","Oat","Almond"]):
            ttk.Radiobutton(milk_box, text=m, value=m, variable=self.milk_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Sugar
        sugar_box = ttk.Labelframe(body, text="Sugar")
        sugar_box.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.sugar_var = tk.IntVar(value=0)
        ttk.Scale(sugar_box, from_=0, to=3, orient="horizontal", command=lambda _=None: self._update_custom(), variable=self.sugar_var).pack(fill="x", padx=10, pady=10)
        ttk.Label(sugar_box, text="0–3 tsp (optional)", style="Sub.TLabel").pack()

        # Strength
        strong_box = ttk.Labelframe(body, text="Strength")
        strong_box.grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        self.strength_var = tk.IntVar(value=2)
        for i, s in enumerate([1,2,3]):
            ttk.Radiobutton(strong_box, text=str(s), value=s, variable=self.strength_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Extras
        extras_box = ttk.Labelframe(body, text="Extras")
        extras_box.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=8, pady=8)
        self.extra_vars: Dict[str, tk.BooleanVar] = {}
        for i, k in enumerate(["Extra shot","Vanilla","Caramel","Hazelnut"]):
            var = tk.BooleanVar(value=False)
            self.extra_vars[k] = var
            ttk.Checkbutton(extras_box, text=f"{k}", variable=var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Summary & price
        side = ttk.Frame(f)
        side.pack(fill="x")
        self.summary_var = tk.StringVar()
        self.price_var = tk.StringVar()
        ttk.Label(side, textvariable=self.summary_var, style="Sub.TLabel").pack(side="left")
        ttk.Label(side, textvariable=self.price_var, style="Price.TLabel").pack(side="right")

        nav = ttk.Frame(f)
        nav.pack(fill="x", pady=(8,0))
        ttk.Button(nav, text="Back", command=self._back).pack(side="left")
        ttk.Button(nav, text="Next: Review Bill", style="Primary.TButton", command=self._to_review).pack(side="right")

        for c in range(2):
            body.grid_columnconfigure(c, weight=1)

    def _update_custom(self):
        extras = {k:v.get() for k,v in self.extra_vars.items()}
        self.core.set_customise(size=self.size_var.get(), milk=self.milk_var.get(), sugar=int(self.sugar_var.get()), strength=int(self.strength_var.get()), extras=extras)
        self._update_price()

    def _update_price(self):
        price = self.core.compute_price(self.core.order)
        o = self.core.order
        self.price_var.set(f"£{price/100:.2f}")
        parts = [o.order_type, o.base, f"Size {o.size}", o.milk, f"Sugar {o.sugar} tsp", f"Strength {o.strength}"]
        for k, v in o.extras.items():
            if v: parts.append(k)
        self.summary_var.set("  •  ".join(p for p in parts if p))

    def _to_review(self):
        msg = self.core.ready_for_review()
        self.status.set(msg)
        if self.core.state == State.REVIEW:
            self._refresh_review()
            self.show_frame("review")

    # --------------------- REVIEW (BILL) ---------------------
    def _build_review(self):
        f = ttk.Frame(self.container)
        self.frames["review"] = f
        ttk.Label(f, text="Review & Bill", style="Title.TLabel").pack(anchor="w")
        self.bill_text = tk.StringVar()
        ttk.Label(f, textvariable=self.bill_text, style="Mono.TLabel", justify="left").pack(fill="x", pady=10)
        nav = ttk.Frame(f)
        nav.pack(fill="x")
        ttk.Button(nav, text="Back", command=self._back).pack(side="left")
        ttk.Button(nav, text="Confirm & Start", style="Primary.TButton", command=self._start_preparing).pack(side="right")

    def _refresh_review(self):
        o = self.core.order
        lines = []
        add = lines.append
        add(f"Order type: {o.order_type}")
        add(f"Drink: {o.base}")
        add(f"Size: {o.size}")
        add(f"Milk: {o.milk}")
        add(f"Sugar: {o.sugar} tsp")
        add(f"Strength: {o.strength}")
        extras = ", ".join(k for k,v in o.extras.items() if v) or "None"
        add(f"Extras: {extras}")
        add("")
        price = self.core.compute_price(o)
        add(f"TOTAL: £{price/100:.2f}")
        self.bill_text.set("\n".join(lines))

    def _start_preparing(self):
        ok, msg, _ = self.core.confirm_prepare()
        self.status.set(msg)
        if ok:
            self.show_frame("preparing")
            self._simulate_prepare()

    # --------------------- PREPARING (progress) ---------------------
    def _build_preparing(self):
        f = ttk.Frame(self.container)
        self.frames["preparing"] = f
        ttk.Label(f, text="Preparing your coffee…", style="Title.TLabel").pack(pady=(20,10))
        ttk.Label(f, text="Please wait while your coffee is getting ready.", style="Sub.TLabel").pack(pady=(0,10))
        self.progress = ttk.Progressbar(f, maximum=100, length=600)
        self.progress.pack(pady=10)
        self.prep_status = tk.StringVar(value="Heating water • Grinding beans • Brewing…")
        ttk.Label(f, textvariable=self.prep_status, style="Sub.TLabel").pack(pady=6)

    def _simulate_prepare(self):
        self.progress['value'] = 0
        steps, delay = 40, 60
        milestones = {10:"Heating water…", 50:"Brewing…", 80:"Finishing touch…"}
        def step(i):
            if i > steps:
                ok, msg = self.core.finish_prepare()
                self.status.set(msg)
                self._refresh_inventory()
                self.show_frame("welcome")
                return
            pct = int(i/steps*100)
            if pct in milestones:
                self.prep_status.set(milestones[pct])
            self.progress['value'] = pct
            self.after(delay, lambda: step(i+1))
        step(0)

    # --------------------- common helpers ---------------------
    def _toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme(self.theme)

    def _toggle_oos(self):
        if self.core.state == State.OUT_OF_SERVICE:
            self.core.state = State.WELCOME
            self.oos_btn.config(text="Set Out-of-Service")
        else:
            self.core.state = State.OUT_OF_SERVICE
            self.oos_btn.config(text="Set In-Service")

    def _restock(self):
        self.core.restock()
        self._refresh_inventory()

    def _cancel(self):
        self.core.reset_order()
        self.show_frame("welcome")
        self._refresh_inventory()

    def _back(self):
        # navigate one step back based on visible frame
        if self.frames["preparing"].winfo_ismapped():
            return  # cannot go back while preparing
        if self.frames["review"].winfo_ismapped():
            self.show_frame("customize"); return
        if self.frames["customize"].winfo_ismapped():
            self.show_frame("select"); return
        if self.frames["select"].winfo_ismapped():
            self.show_frame("order_type"); return
        if self.frames["order_type"].winfo_ismapped():
            self.show_frame("order_prompt"); return
        if self.frames["order_prompt"].winfo_ismapped():
            self.show_frame("welcome"); return
        self.show_frame("welcome")

    def _next(self):
        # convenience for demo
        if self.frames["welcome"].winfo_ismapped():
            self._start(); return
        if self.frames["order_prompt"].winfo_ismapped():
            self._to_type(); return

    def _refresh_inventory(self):
        inv = self.core.inventory
        txt = f"Water {inv['water']}ml | Beans {inv['beans']}g | Milk {inv['milk']}ml"
        if "inv_var" in self.__dict__:
            self.inv_var.set(txt)

# =============================== ENTRY ===============================
if __name__ == "__main__":
    app = WizardApp(CoffeeMachineCore())
    app.mainloop()
