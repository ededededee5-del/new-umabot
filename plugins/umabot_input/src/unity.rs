//! Everything that touches the game: IL2CPP lookups and Unity's UI event system. Only ever runs on the game's main
//! thread (see `mainthread.rs`). Needs the running game to exercise, so the first real tap is a live check.
//!
//! The tap mirrors what Unity's `StandaloneInputModule` does for a mouse click (and what the design note in
//! docs/research/umabot-speedups/12-click-plugin.md describes):
//!   1. `EventSystem.current.RaycastAll(pointerEventData, list)` finds the UI objects under the point, topmost first.
//!   2. pointerDown goes up the parents of the first hit until one handles it, pointerUp goes to that object, and
//!      pointerClick goes to it too when it is also the object that takes clicks.
//! `ExecuteEvents.ExecuteHierarchy` is a generic method, which can't be called through the IL2CPP C API, so its
//! logic is done here with the non-generic pieces: `GameObject.GetComponents(Type)` and the interface methods.
//!
//! Nothing here takes a method name or an object from the client: the only inputs are two numbers.

use std::collections::HashMap;
use std::ffi::{CStr, CString, c_char, c_void};
use std::ptr::null_mut;

use serde_json::{Value, json};

use crate::host;

/// The press `tap` started and `tap_up` releases (pointers kept as integers so the state is Send).
struct Press {
    ped_handle: u32,
    pressed: Option<u32>,  // a GC handle: the pressed object stays a valid managed object until the release
    click_target: Option<usize>,
    info: Value,
}

static PRESS: std::sync::Mutex<Option<Press>> = std::sync::Mutex::new(None);
/// GC handles to the objects the virtual pointer is over (hit and parents), for pointerExit on the next tap.
static ENTERED: std::sync::Mutex<Vec<u32>> = std::sync::Mutex::new(Vec::new());
use crate::protocol::client_to_unity;

pub type P = *mut c_void;
pub type GetApi = extern "C" fn(*const c_char) -> P;

/// Names a client can ever cause us to resolve: none. Everything below is fixed.
const MAX_CHAIN: usize = 40;
const MAX_RESULTS_SCANNED: usize = 64;

// ---------------------------------------------------------------- Hachimi side

/// The Hachimi plugin-API functions this plugin uses, fetched by name through `get_api` (the v3 mechanism). A name
/// Hachimi doesn't know gives null, which refuses to start: that is the layout check (it can't be fooled by a
/// shifted struct the way a hand-copied `Vtable` could).
#[derive(Clone, Copy)]
pub struct Host {
    pub resolve_symbol: unsafe extern "C" fn(*const c_char) -> P,
    pub get_assembly_image: unsafe extern "C" fn(*const c_char) -> P,
    pub get_class: unsafe extern "C" fn(P, *const c_char, *const c_char) -> P,
    pub object_new: unsafe extern "C" fn(P) -> P,
    pub unbox: unsafe extern "C" fn(P) -> P,
    pub get_field_from_name: unsafe extern "C" fn(P, *const c_char) -> P,
    pub get_field_value: unsafe extern "C" fn(P, P, P),
    pub set_field_value: Option<unsafe extern "C" fn(P, P, P)>,
    pub class_get_methods: unsafe extern "C" fn(P, *mut P) -> P,
    pub get_main_thread: unsafe extern "C" fn() -> P,
    pub schedule_on_thread: unsafe extern "C" fn(P, unsafe extern "C" fn()),
    pub string_chars: unsafe extern "C" fn(P) -> *mut u16,
    pub string_length: unsafe extern "C" fn(P) -> i32,
    pub log: unsafe extern "C" fn(i32, *const c_char, *const c_char),
    /// optional: Unity internal calls (stripped managed wrappers, e.g. Application.set_runInBackground in this game)
    pub resolve_icall: Option<unsafe extern "C" fn(*const c_char) -> P>,
    /// optional: Hachimi's interceptor (MinHook), for the input hooks behind `back`
    pub hachimi_instance: Option<unsafe extern "C" fn() -> P>,
    pub get_interceptor: Option<unsafe extern "C" fn(P) -> P>,
    /// `interceptor_hook(interceptor, original, hook) -> trampoline` (null on failure)
    pub interceptor_hook: Option<unsafe extern "C" fn(P, P, P) -> P>,
}

macro_rules! api {
    ($get:expr, $name:literal) => {{
        let p = $get(concat!($name, "\0").as_ptr() as *const c_char);
        if p.is_null() {
            return Err(format!("Hachimi has no plugin API function {:?}: wrong Hachimi version", $name));
        }
        std::mem::transmute(p)
    }};
}

impl Host {
    pub unsafe fn from_get_api(get: GetApi) -> Result<Host, String> {
        unsafe {
            Ok(Host {
                resolve_symbol: api!(get, "il2cpp_resolve_symbol"),
                get_assembly_image: api!(get, "il2cpp_get_assembly_image"),
                get_class: api!(get, "il2cpp_get_class"),
                object_new: api!(get, "il2cpp_object_new"),
                unbox: api!(get, "il2cpp_unbox"),
                get_field_from_name: api!(get, "il2cpp_get_field_from_name"),
                get_field_value: api!(get, "il2cpp_get_field_value"),
                set_field_value: {
                    let p = get(c"il2cpp_set_field_value".as_ptr());
                    if p.is_null() { None } else { Some(std::mem::transmute(p)) }
                },
                class_get_methods: api!(get, "il2cpp_class_get_methods"),
                get_main_thread: api!(get, "il2cpp_get_main_thread"),
                schedule_on_thread: api!(get, "il2cpp_schedule_on_thread"),
                string_chars: api!(get, "il2cpp_string_chars"),
                string_length: api!(get, "il2cpp_string_length"),
                log: api!(get, "log"),
                resolve_icall: {
                    let p = get(c"il2cpp_resolve_icall".as_ptr());
                    if p.is_null() { None } else { Some(std::mem::transmute(p)) }
                },
                hachimi_instance: {
                    let p = get(c"hachimi_instance".as_ptr());
                    if p.is_null() { None } else { Some(std::mem::transmute(p)) }
                },
                get_interceptor: {
                    let p = get(c"hachimi_get_interceptor".as_ptr());
                    if p.is_null() { None } else { Some(std::mem::transmute(p)) }
                },
                interceptor_hook: {
                    let p = get(c"interceptor_hook".as_ptr());
                    if p.is_null() { None } else { Some(std::mem::transmute(p)) }
                },
            })
        }
    }
}

// ---------------------------------------------------------------- raw IL2CPP exports (via il2cpp_resolve_symbol)

struct Raw {
    runtime_invoke: unsafe extern "C" fn(P, P, *mut P, *mut P) -> P,
    class_from_type: unsafe extern "C" fn(P) -> P,
    class_get_name: unsafe extern "C" fn(P) -> *const c_char,
    class_get_parent: unsafe extern "C" fn(P) -> P,
    class_is_assignable_from: unsafe extern "C" fn(P, P) -> bool,
    class_get_type: unsafe extern "C" fn(P) -> P,
    class_value_size: unsafe extern "C" fn(P, *mut u32) -> i32,
    type_get_object: unsafe extern "C" fn(P) -> P,
    object_get_virtual_method: unsafe extern "C" fn(P, P) -> P,
    object_get_class: unsafe extern "C" fn(P) -> P,
    method_get_name: unsafe extern "C" fn(P) -> *const c_char,
    method_get_param_count: unsafe extern "C" fn(P) -> u32,
    method_get_param: unsafe extern "C" fn(P, u32) -> P,
    gchandle_new: unsafe extern "C" fn(P, bool) -> u32,
    gchandle_get_target: unsafe extern "C" fn(u32) -> P,
    gchandle_free: unsafe extern "C" fn(u32),
}

impl Raw {
    unsafe fn load(h: &Host) -> Result<Raw, String> {
        macro_rules! sym {
            ($name:literal) => {{
                let p = unsafe { (h.resolve_symbol)(concat!($name, "\0").as_ptr() as *const c_char) };
                if p.is_null() {
                    return Err(format!("the game has no {}", $name));
                }
                unsafe { std::mem::transmute(p) }
            }};
        }
        Ok(Raw {
            runtime_invoke: sym!("il2cpp_runtime_invoke"),
            class_from_type: sym!("il2cpp_class_from_type"),
            class_get_name: sym!("il2cpp_class_get_name"),
            class_get_parent: sym!("il2cpp_class_get_parent"),
            class_is_assignable_from: sym!("il2cpp_class_is_assignable_from"),
            class_get_type: sym!("il2cpp_class_get_type"),
            class_value_size: sym!("il2cpp_class_value_size"),
            type_get_object: sym!("il2cpp_type_get_object"),
            object_get_virtual_method: sym!("il2cpp_object_get_virtual_method"),
            object_get_class: sym!("il2cpp_object_get_class"),
            method_get_name: sym!("il2cpp_method_get_name"),
            method_get_param_count: sym!("il2cpp_method_get_param_count"),
            method_get_param: sym!("il2cpp_method_get_param"),
            gchandle_new: sym!("il2cpp_gchandle_new"),
            gchandle_get_target: sym!("il2cpp_gchandle_get_target"),
            gchandle_free: sym!("il2cpp_gchandle_free"),
        })
    }
}

// ---------------------------------------------------------------- resolved Unity classes and methods

struct Iface {
    /// The IPointer...Handler interface's `OnPointer...` method, as declared on the interface.
    method: P,
    /// `typeof(IPointer...Handler)`, for GameObject.GetComponents(Type).
    type_object: P,
}

/// What `scroll` needs (best effort: without it the taps still work).
struct ScrollApi {
    /// `typeof(UnityEngine.UI.ScrollRect)`, for GetComponent(Type).
    type_object: P,
    get_content: P,
    f_content: P,
    f_vertical: P,
    stop_movement: P,
    get_anchored: P,
    set_anchored: P,
    ic_get_anchored: P,
    ic_set_anchored: P,
}

#[derive(Default)]
struct Setters {
    by_name: HashMap<&'static str, P>,
}

pub struct Unity {
    h: Host,
    r: Raw,
    // classes
    c_behaviour: P,
    c_game_object: P,
    c_ped: P,
    c_list: P,
    // value-type size of RaycastResult (the stride of the list's array)
    raycast_result_size: usize,
    // static / instance methods
    m_set_run_in_bg: P,
    m_get_run_in_bg: P,
    ic_set_run_in_bg: P,
    ic_get_run_in_bg: P,
    m_screen_w: P,
    m_screen_h: P,
    m_es_current: P,
    m_es_raycast_all: P,
    m_ped_ctor: P,
    m_list_ctor: P,
    m_get_components: P,
    m_get_component: P,
    ic_get_component: P,
    m_get_transform: P,
    m_get_parent: P,
    m_comp_game_object: P,
    m_get_name: P,
    m_active_and_enabled: P,
    f_list_items: P,
    f_list_size: P,
    down: Iface,
    up: Iface,
    click: Iface,
    enter: Iface,
    f_cached_ptr: P,
    exit: Iface,
    /// optional (IPointerMoveHandler, Unity 2021+): None-like when method is null
    moved: Iface,
    ped_set: Setters,
    scroll: Option<ScrollApi>,
    scroll_err: String,
}

// Raw pointers into the game's metadata: valid for the process lifetime, only used on the main thread.
unsafe impl Send for Unity {}
unsafe impl Sync for Unity {}

fn cstr(s: &str) -> CString {
    CString::new(s).expect("no NUL in fixed names")
}

impl Unity {
    pub unsafe fn load(h: Host) -> Result<Unity, String> {
        unsafe {
            let r = Raw::load(&h)?;
            let core = (h.get_assembly_image)(c"UnityEngine.CoreModule.dll".as_ptr());
            if core.is_null() {
                return Err("UnityEngine.CoreModule.dll not found".into());
            }
            let ui = (h.get_assembly_image)(c"UnityEngine.UI.dll".as_ptr());
            if ui.is_null() {
                return Err("UnityEngine.UI.dll not found (does this game use uGUI?)".into());
            }
            let class = |img: P, ns: &str, name: &str| -> Result<P, String> {
                let c = (h.get_class)(img, cstr(ns).as_ptr(), cstr(name).as_ptr());
                if c.is_null() { Err(format!("class {ns}.{name} not found")) } else { Ok(c) }
            };
            let mut u = Unity {
                h,
                r,
                c_behaviour: class(core, "UnityEngine", "Behaviour")?,
                c_game_object: class(core, "UnityEngine", "GameObject")?,
                c_ped: class(ui, "UnityEngine.EventSystems", "PointerEventData")?,
                c_list: null_mut(),
                raycast_result_size: 0,
                m_set_run_in_bg: null_mut(),
                m_get_run_in_bg: null_mut(),
                ic_set_run_in_bg: null_mut(),
                ic_get_run_in_bg: null_mut(),
                m_screen_w: null_mut(),
                m_screen_h: null_mut(),
                m_es_current: null_mut(),
                m_es_raycast_all: null_mut(),
                m_ped_ctor: null_mut(),
                m_list_ctor: null_mut(),
                m_get_components: null_mut(),
                m_get_component: null_mut(),
                ic_get_component: null_mut(),
                m_get_transform: null_mut(),
                m_get_parent: null_mut(),
                m_comp_game_object: null_mut(),
                m_get_name: null_mut(),
                m_active_and_enabled: null_mut(),
                f_list_items: null_mut(),
                f_list_size: null_mut(),
                down: Iface { method: null_mut(), type_object: null_mut() },
                up: Iface { method: null_mut(), type_object: null_mut() },
                click: Iface { method: null_mut(), type_object: null_mut() },
                enter: Iface { method: null_mut(), type_object: null_mut() },
                f_cached_ptr: null_mut(),
                exit: Iface { method: null_mut(), type_object: null_mut() },
                moved: Iface { method: null_mut(), type_object: null_mut() },
                ped_set: Setters::default(),
                scroll: None,
                scroll_err: String::new(),
            };
            let app = class(core, "UnityEngine", "Application")?;
            let screen = class(core, "UnityEngine", "Screen")?;
            let es = class(ui, "UnityEngine.EventSystems", "EventSystem")?;
            let go = u.c_game_object;
            let transform = class(core, "UnityEngine", "Transform")?;
            let component = class(core, "UnityEngine", "Component")?;
            let object = class(core, "UnityEngine", "Object")?;
            // a destroyed UnityEngine.Object has m_CachedPtr 0 (checked before touching an object after a frame)
            u.f_cached_ptr = (u.h.get_field_from_name)(object, c"m_CachedPtr".as_ptr());
            let rr = class(ui, "UnityEngine.EventSystems", "RaycastResult")?;

            // collect every missing method, so one live start reports them all
            let missing = std::cell::RefCell::new(Vec::<String>::new());
            let need = |m: Option<P>, what: &str| -> Result<P, String> {
                Ok(m.unwrap_or_else(|| {
                    missing.borrow_mut().push(what.to_string());
                    null_mut()
                }))
            };
            // Optional: this game's build strips the managed wrappers (live 2026-11-14: "set_runInBackground not
            // found"); the internal calls are tried instead, and without either the plugin still taps.
            u.m_set_run_in_bg = u.find_method(app, "set_runInBackground", 1, None).unwrap_or(null_mut());
            u.m_get_run_in_bg = u.find_method(app, "get_runInBackground", 0, None).unwrap_or(null_mut());
            if let Some(ri) = h.resolve_icall {
                u.ic_set_run_in_bg = ri(c"UnityEngine.Application::set_runInBackground(System.Boolean)".as_ptr());
                u.ic_get_run_in_bg = ri(c"UnityEngine.Application::get_runInBackground()".as_ptr());
            }
            u.m_screen_w = need(u.find_method(screen, "get_width", 0, None), "Screen.get_width")?;
            u.m_screen_h = need(u.find_method(screen, "get_height", 0, None), "Screen.get_height")?;
            u.m_es_current = need(u.find_method(es, "get_current", 0, None), "EventSystem.get_current")?;
            u.m_es_raycast_all = need(u.find_method(es, "RaycastAll", 2, None), "EventSystem.RaycastAll")?;
            u.m_ped_ctor = need(u.find_method(u.c_ped, ".ctor", 1, None), "PointerEventData..ctor")?;
            // GetComponents(Type) is stripped in this game (live 2026-11-14): fall back to GetComponent(Type), the
            // method, then its internal call. One handler per object per interface covers the game's buttons.
            u.m_get_components = u.find_method(go, "GetComponents", 1, Some("Type")).unwrap_or(null_mut());
            if u.m_get_components.is_null() {
                u.m_get_component = u.find_method(go, "GetComponent", 1, Some("Type")).unwrap_or(null_mut());
                if u.m_get_component.is_null()
                    && let Some(ri) = h.resolve_icall
                {
                    u.ic_get_component = ri(c"UnityEngine.GameObject::GetComponent(System.Type)".as_ptr());
                }
                if u.m_get_component.is_null() && u.ic_get_component.is_null() {
                    need(None, "GameObject.GetComponents(Type) / GetComponent(Type)")?;
                }
            }
            u.m_get_transform = need(u.find_method(go, "get_transform", 0, None), "GameObject.get_transform")?;
            u.m_get_parent = need(u.find_method(transform, "get_parent", 0, None), "Transform.get_parent")?;
            u.m_comp_game_object = need(u.find_method(component, "get_gameObject", 0, None), "Component.get_gameObject")?;
            u.m_get_name = need(u.find_method(object, "get_name", 0, None), "Object.get_name")?;
            u.m_active_and_enabled =
                need(u.find_method(u.c_behaviour, "get_isActiveAndEnabled", 0, None), "Behaviour.get_isActiveAndEnabled")?;

            if !missing.borrow().is_empty() {
                return Err(format!("methods not found: {}", missing.borrow().join(", ")));
            }
            // List<RaycastResult>: take the class from RaycastAll's own second parameter (a generic instance can't
            // be looked up by name).
            let list_type = (u.r.method_get_param)(u.m_es_raycast_all, 1);
            if list_type.is_null() {
                return Err("RaycastAll has no second parameter".into());
            }
            u.c_list = (u.r.class_from_type)(list_type);
            if u.c_list.is_null() {
                return Err("List<RaycastResult> class not found".into());
            }
            u.m_list_ctor = need(u.find_method(u.c_list, ".ctor", 0, None), "List<RaycastResult>..ctor")?;
            u.f_list_items = (u.h.get_field_from_name)(u.c_list, c"_items".as_ptr());
            u.f_list_size = (u.h.get_field_from_name)(u.c_list, c"_size".as_ptr());
            if u.f_list_items.is_null() || u.f_list_size.is_null() {
                return Err("List<T> fields _items/_size not found".into());
            }
            let mut align = 0u32;
            let size = (u.r.class_value_size)(rr, &mut align);
            if !(16..=512).contains(&size) {
                return Err(format!("RaycastResult has a strange size ({size})"));
            }
            u.raycast_result_size = size as usize;

            u.down = u.iface(ui, "IPointerDownHandler", "OnPointerDown")?;
            u.up = u.iface(ui, "IPointerUpHandler", "OnPointerUp")?;
            u.click = u.iface(ui, "IPointerClickHandler", "OnPointerClick")?;
            u.enter = u.iface(ui, "IPointerEnterHandler", "OnPointerEnter")?;
            u.exit = u.iface(ui, "IPointerExitHandler", "OnPointerExit")?;
            // A real mouse also sends pointerMove (Unity 2021+); the PC training tiles may track the tile under the
            // pointer from it. Optional: an older uGUI has no IPointerMoveHandler.
            if let Ok(m) = u.iface(ui, "IPointerMoveHandler", "OnPointerMove") {
                u.moved = m;
            }

            // Property setters on the event data. Best effort except `position`, which the raycast needs.
            for (name, argc) in [
                ("set_position", 1),
                ("set_pressPosition", 1),
                ("set_pointerCurrentRaycast", 1),
                ("set_pointerPressRaycast", 1),
                ("set_pointerPress", 1),
                ("set_rawPointerPress", 1),
                ("set_eligibleForClick", 1),
                ("set_clickCount", 1),
                ("set_pointerId", 1),
            ] {
                if let Some(m) = u.find_method(u.c_ped, name, argc, None) {
                    u.ped_set.by_name.insert(name, m);
                }
            }
            if !u.ped_set.by_name.contains_key("set_position") {
                return Err("PointerEventData.set_position not found".into());
            }
            match u.load_scroll(core, ui) {
                Ok(s) => u.scroll = Some(s),
                Err(e) => {
                    host::warn(&format!("scroll is disabled: {e}"));
                    u.scroll_err = e;
                }
            }
            Ok(u)
        }
    }

    /// ScrollRect and RectTransform pieces for `scroll`. Managed wrappers are tried first, then the field
    /// (`m_Content`) / internal calls, because this game strips many wrappers.
    unsafe fn load_scroll(&self, core: P, ui: P) -> Result<ScrollApi, String> {
        unsafe {
            let h = &self.h;
            let sr = (h.get_class)(ui, c"UnityEngine.UI".as_ptr(), c"ScrollRect".as_ptr());
            if sr.is_null() {
                return Err("class UnityEngine.UI.ScrollRect not found".into());
            }
            let rt = (h.get_class)(core, c"UnityEngine".as_ptr(), c"RectTransform".as_ptr());
            if rt.is_null() {
                return Err("class UnityEngine.RectTransform not found".into());
            }
            let type_object = (self.r.type_get_object)((self.r.class_get_type)(sr));
            if type_object.is_null() {
                return Err("no Type object for ScrollRect".into());
            }
            let get_content = self.find_method(sr, "get_content", 0, None).unwrap_or(null_mut());
            let f_content = (h.get_field_from_name)(sr, c"m_Content".as_ptr());
            if get_content.is_null() && f_content.is_null() {
                return Err("ScrollRect.content is unreachable (get_content and m_Content both missing)".into());
            }
            let mut s = ScrollApi {
                type_object,
                get_content,
                f_content,
                f_vertical: (h.get_field_from_name)(sr, c"m_Vertical".as_ptr()),
                stop_movement: self.find_method(sr, "StopMovement", 0, None).unwrap_or(null_mut()),
                get_anchored: self.find_method(rt, "get_anchoredPosition", 0, None).unwrap_or(null_mut()),
                set_anchored: self.find_method(rt, "set_anchoredPosition", 1, None).unwrap_or(null_mut()),
                ic_get_anchored: null_mut(),
                ic_set_anchored: null_mut(),
            };
            if let Some(ri) = h.resolve_icall {
                s.ic_get_anchored =
                    ri(c"UnityEngine.RectTransform::get_anchoredPosition_Injected(UnityEngine.Vector2&)".as_ptr());
                s.ic_set_anchored =
                    ri(c"UnityEngine.RectTransform::set_anchoredPosition_Injected(UnityEngine.Vector2&)".as_ptr());
            }
            if (s.get_anchored.is_null() && s.ic_get_anchored.is_null())
                || (s.set_anchored.is_null() && s.ic_set_anchored.is_null())
            {
                return Err("RectTransform.anchoredPosition is unreachable (property and internal calls missing)".into());
            }
            Ok(s)
        }
    }

    unsafe fn iface(&self, ui: P, class_name: &str, method: &str) -> Result<Iface, String> {
        unsafe {
            let c = (self.h.get_class)(ui, c"UnityEngine.EventSystems".as_ptr(), cstr(class_name).as_ptr());
            if c.is_null() {
                return Err(format!("interface {class_name} not found"));
            }
            let m = self.find_method(c, method, 1, None).ok_or_else(|| format!("{class_name}.{method} not found"))?;
            let t = (self.r.class_get_type)(c);
            let type_object = (self.r.type_get_object)(t);
            if type_object.is_null() {
                return Err(format!("no Type object for {class_name}"));
            }
            Ok(Iface { method: m, type_object })
        }
    }

    /// A method by name and argument count, looking in parent classes too. `first_param` (a class name such as
    /// "Type") tells apart overloads with the same count.
    unsafe fn find_method(&self, mut class: P, name: &str, argc: u32, first_param: Option<&str>) -> Option<P> {
        unsafe {
            while !class.is_null() {
                let mut iter: P = null_mut();
                loop {
                    let m = (self.h.class_get_methods)(class, &mut iter);
                    if m.is_null() {
                        break;
                    }
                    let n = (self.r.method_get_name)(m);
                    if n.is_null() || CStr::from_ptr(n).to_bytes() != name.as_bytes() {
                        continue;
                    }
                    if (self.r.method_get_param_count)(m) != argc {
                        continue;
                    }
                    if let Some(want) = first_param {
                        let t = (self.r.method_get_param)(m, 0);
                        if t.is_null() {
                            continue;
                        }
                        let pc = (self.r.class_from_type)(t);
                        if pc.is_null() || self.class_name(pc) != want {
                            continue;
                        }
                    }
                    return Some(m);
                }
                class = (self.r.class_get_parent)(class);
            }
            None
        }
    }

    unsafe fn class_name(&self, class: P) -> String {
        unsafe {
            let n = (self.r.class_get_name)(class);
            if n.is_null() { String::new() } else { CStr::from_ptr(n).to_string_lossy().into_owned() }
        }
    }

    unsafe fn invoke(&self, m: P, obj: P, args: &mut [P]) -> Result<P, String> {
        unsafe {
            let mut exc: P = null_mut();
            let argp = if args.is_empty() { null_mut() } else { args.as_mut_ptr() };
            let r = (self.r.runtime_invoke)(m, obj, argp, &mut exc);
            if !exc.is_null() {
                let name = CStr::from_ptr((self.r.method_get_name)(m)).to_string_lossy().into_owned();
                return Err(format!("the game threw an exception in {name}"));
            }
            Ok(r)
        }
    }

    unsafe fn unbox_i32(&self, boxed: P) -> Result<i32, String> {
        if boxed.is_null() {
            return Err("expected a number, got null".into());
        }
        Ok(unsafe { *((self.h.unbox)(boxed) as *const i32) })
    }

    unsafe fn unbox_bool(&self, boxed: P) -> Result<bool, String> {
        if boxed.is_null() {
            return Err("expected a bool, got null".into());
        }
        Ok(unsafe { *((self.h.unbox)(boxed) as *const u8) != 0 })
    }

    unsafe fn string(&self, s: P) -> String {
        unsafe {
            if s.is_null() {
                return String::new();
            }
            let len = (self.h.string_length)(s);
            let chars = (self.h.string_chars)(s);
            if chars.is_null() || !(0..=4096).contains(&len) {
                return String::new();
            }
            String::from_utf16_lossy(std::slice::from_raw_parts(chars, len as usize))
        }
    }

    unsafe fn name_of(&self, game_object: P) -> String {
        unsafe {
            match self.invoke(self.m_get_name, game_object, &mut []) {
                Ok(s) => self.string(s),
                Err(_) => "?".into(),
            }
        }
    }

    // ------------------------------------------------------------ commands

    pub unsafe fn screen_size(&self) -> Result<(i32, i32), String> {
        unsafe {
            let w = self.unbox_i32(self.invoke(self.m_screen_w, null_mut(), &mut [])?)?;
            let h = self.unbox_i32(self.invoke(self.m_screen_h, null_mut(), &mut [])?)?;
            Ok((w, h))
        }
    }

    pub unsafe fn run_in_background(&self) -> Result<bool, String> {
        unsafe {
            if !self.m_get_run_in_bg.is_null() {
                return self.unbox_bool(self.invoke(self.m_get_run_in_bg, null_mut(), &mut [])?);
            }
            if !self.ic_get_run_in_bg.is_null() {
                let f: unsafe extern "C" fn() -> u8 = std::mem::transmute(self.ic_get_run_in_bg);
                return Ok(f() != 0);
            }
            Err("Application.runInBackground is not reachable (method and internal call both missing)".into())
        }
    }

    pub unsafe fn set_run_in_background(&self, on: bool) -> Result<(), String> {
        unsafe {
            if !self.m_set_run_in_bg.is_null() {
                let mut v: u8 = on as u8;
                self.invoke(self.m_set_run_in_bg, null_mut(), &mut [&mut v as *mut u8 as P])?;
                return Ok(());
            }
            if !self.ic_set_run_in_bg.is_null() {
                let f: unsafe extern "C" fn(u8) = std::mem::transmute(self.ic_set_run_in_bg);
                f(on as u8);
                return Ok(());
            }
            Err("Application.runInBackground is not reachable (method and internal call both missing)".into())
        }
    }

    pub unsafe fn ping(&self) -> Result<Value, String> {
        unsafe {
            let (w, h) = self.screen_size()?;
            Ok(json!({
                "plugin": "umabot_input",
                "plugin_version": env!("CARGO_PKG_VERSION"),
                "plugin_api": host::PLUGIN_API_VERSION,
                "hachimi_built_for": host::HACHIMI_BUILT_FOR,
                "screen": [w, h],
                "run_in_background": self.run_in_background().unwrap_or(false),
                "back_hooks": crate::hooks::installed(),
                "vmouse": crate::hooks::vmouse_ready(),
                "back_frame": if crate::hooks::uses_frame_count() { "frame" } else { "20ms" },
                "scroll": self.scroll.is_some(),
                "pid": std::process::id(),
            }))
        }
    }

    /// Parents of `go`, starting with `go` itself.
    unsafe fn chain(&self, go: P) -> Vec<P> {
        unsafe {
            let mut out = vec![go];
            let mut cur = go;
            while out.len() < MAX_CHAIN {
                let Ok(t) = self.invoke(self.m_get_transform, cur, &mut []) else { break };
                if t.is_null() {
                    break;
                }
                let Ok(parent) = self.invoke(self.m_get_parent, t, &mut []) else { break };
                if parent.is_null() {
                    break;
                }
                let Ok(pgo) = self.invoke(self.m_comp_game_object, parent, &mut []) else { break };
                if pgo.is_null() {
                    break;
                }
                out.push(pgo);
                cur = pgo;
            }
            out
        }
    }

    fn path_of(&self, chain: &[P]) -> String {
        let names: Vec<String> = chain.iter().rev().map(|&g| unsafe { self.name_of(g) }).collect();
        names.join("/")
    }

    /// Build a PointerEventData at the point and raycast. Returns the event data and the first hit, if any:
    /// (game object, pointer to its RaycastResult inside the list's array).
    unsafe fn raycast(&self, ux: f32, uy: f32) -> Result<(P, Option<(P, P)>), String> {
        unsafe {
            let es = self.invoke(self.m_es_current, null_mut(), &mut [])?;
            if es.is_null() {
                return Err("no EventSystem.current (is a scene loaded?)".into());
            }
            let ped = (self.h.object_new)(self.c_ped);
            if ped.is_null() {
                return Err("couldn't create PointerEventData".into());
            }
            self.invoke(self.m_ped_ctor, ped, &mut [es])?;
            let mut pos = [ux, uy];
            self.set(ped, "set_position", &mut [pos.as_mut_ptr() as P], true)?;

            let list = (self.h.object_new)(self.c_list);
            if list.is_null() {
                return Err("couldn't create the result list".into());
            }
            self.invoke(self.m_list_ctor, list, &mut [])?;
            self.invoke(self.m_es_raycast_all, es, &mut [ped, list])?;

            let mut size: i32 = 0;
            (self.h.get_field_value)(list, self.f_list_size, &mut size as *mut i32 as P);
            let mut items: P = null_mut();
            (self.h.get_field_value)(list, self.f_list_items, &mut items as *mut P as P);
            if size <= 0 || items.is_null() {
                return Ok((ped, None));
            }
            // Il2CppArray: klass, monitor, bounds, max_length (usize), then the elements.
            let max_len = *((items as *const usize).add(3));
            let count = (size as usize).min(max_len).min(MAX_RESULTS_SCANNED);
            let base = (items as *const u8).add(32);
            for i in 0..count {
                let elem = base.add(i * self.raycast_result_size) as *mut u8;
                // RaycastResult's first field is m_gameObject.
                let go = *(elem as *const P);
                if go.is_null() {
                    continue;
                }
                if (self.r.object_get_class)(go) != self.c_game_object {
                    return Err("the first field of RaycastResult was not a GameObject: layout changed".into());
                }
                return Ok((ped, Some((go, elem as P))));
            }
            Ok((ped, None))
        }
    }

    unsafe fn set(&self, ped: P, setter: &'static str, args: &mut [P], required: bool) -> Result<(), String> {
        unsafe {
            match self.ped_set.by_name.get(setter) {
                Some(&m) => self.invoke(m, ped, args).map(|_| ()),
                None if required => Err(format!("PointerEventData.{setter} not found")),
                None => Ok(()),
            }
        }
    }

    /// Before a virtual-mouse click: tell the EventSystem it has focus (Unity's input module ignores the mouse in an
    /// unfocused window) and report what is under the mapped point (x, y). Clicks nothing itself.
    pub unsafe fn vtap_prepare(&self, x: f64, y: f64) -> Result<Value, String> {
        unsafe {
            let es = self.invoke(self.m_es_current, null_mut(), &mut [])?;
            let mut focus_set = false;
            if !es.is_null()
                && let Some(set) = self.h.set_field_value
            {
                let class = (self.r.object_get_class)(es);
                let f = (self.h.get_field_from_name)(class, c"m_HasFocus".as_ptr());
                if !f.is_null() {
                    let mut yes: u8 = 1;
                    set(es, f, &mut yes as *mut u8 as P);
                    focus_set = true;
                }
            }
            let (w, h) = self.screen_size()?;
            let mut v = self.hit(x, y)?;
            v["focus_set"] = json!(focus_set);
            v["screen_h"] = json!(h);
            v["screen_w"] = json!(w);
            Ok(v)
        }
    }

    /// `look`-only: what is under the point.
    pub unsafe fn hit(&self, x: f64, y: f64) -> Result<Value, String> {
        unsafe {
            let (w, h) = self.screen_size()?;
            let (ux, uy) = client_to_unity(x, y, w, h)
                .ok_or_else(|| format!("point {x},{y} is outside the {w}x{h} game screen"))?;
            let (_ped, hit) = self.raycast(ux, uy)?;
            Ok(match hit {
                None => json!({"hit": null, "message": "nothing under point", "screen": [w, h]}),
                Some((go, _)) => {
                    let chain = self.chain(go);
                    json!({"hit": self.name_of(go), "path": self.path_of(&chain), "screen": [w, h]})
                }
            })
        }
    }

    /// Components of `go` of the type (or an interface it implements), non-null. Uses GetComponents(Type), else
    /// GetComponent(Type) (managed, then its internal call): at most one in that case.
    unsafe fn components_of(&self, go: P, type_object: P) -> Result<Vec<P>, String> {
        unsafe {
            let mut found: Vec<P> = Vec::new();
            if !self.m_get_components.is_null() {
                let arr = self.invoke(self.m_get_components, go, &mut [type_object])?;
                if !arr.is_null() {
                    let len = *((arr as *const usize).add(3));
                    let data = (arr as *const P).add(4);
                    for i in 0..len.min(128) {
                        found.push(*data.add(i));
                    }
                }
            } else if !self.m_get_component.is_null() {
                found.push(self.invoke(self.m_get_component, go, &mut [type_object])?);
            } else {
                let f: unsafe extern "C" fn(P, P) -> P = std::mem::transmute(self.ic_get_component);
                found.push(f(go, type_object));
            }
            found.retain(|c| !c.is_null());
            Ok(found)
        }
    }

    /// Components of `go` that implement `iface` and are active and enabled (`ShouldSendToComponent`).
    unsafe fn handlers(&self, go: P, iface: &Iface) -> Result<Vec<P>, String> {
        unsafe {
            let found = self.components_of(go, iface.type_object)?;
            let mut out = Vec::new();
            for c in found {
                let class = (self.r.object_get_class)(c);
                if (self.r.class_is_assignable_from)(self.c_behaviour, class) {
                    let on = self.invoke(self.m_active_and_enabled, c, &mut []).and_then(|b| self.unbox_bool(b));
                    if !matches!(on, Ok(true)) {
                        continue;
                    }
                }
                out.push(c);
            }
            Ok(out)
        }
    }

    /// Send one event to every handler on `go`; returns how many ran.
    unsafe fn dispatch(&self, go: P, iface: &Iface, ped: P) -> Result<usize, String> {
        unsafe {
            let mut n = 0;
            for c in self.handlers(go, iface)? {
                let imp = (self.r.object_get_virtual_method)(c, iface.method);
                if imp.is_null() {
                    continue;
                }
                match self.invoke(imp, c, &mut [ped]) {
                    Ok(_) => n += 1,
                    Err(e) => host::warn(&format!("handler failed: {e}")),
                }
            }
            Ok(n)
        }
    }

    pub unsafe fn tap(&self, x: f64, y: f64) -> Result<Value, String> {
        unsafe {
            let (w, h) = self.screen_size()?;
            let (ux, uy) = client_to_unity(x, y, w, h)
                .ok_or_else(|| format!("point {x},{y} is outside the {w}x{h} game screen"))?;
            let (ped, hit) = self.raycast(ux, uy)?;
            let Some((go, result_ptr)) = hit else {
                return Ok(json!({"hit": null, "tapped": false, "message": "nothing under point", "screen": [w, h]}));
            };
            let chain = self.chain(go);
            let hit_name = self.name_of(go);
            let path = self.path_of(&chain);

            // Event data a real pointer would carry. Best effort apart from the position.
            let mut pos = [ux, uy];
            let mut yes: u8 = 1;
            let mut one: i32 = 1;
            let mut id: i32 = -1; // the left mouse button's pointer id
            let _ = self.set(ped, "set_pressPosition", &mut [pos.as_mut_ptr() as P], false);
            let _ = self.set(ped, "set_pointerCurrentRaycast", &mut [result_ptr], false);
            let _ = self.set(ped, "set_pointerPressRaycast", &mut [result_ptr], false);
            let _ = self.set(ped, "set_eligibleForClick", &mut [&mut yes as *mut u8 as P], false);
            let _ = self.set(ped, "set_clickCount", &mut [&mut one as *mut i32 as P], false);
            let _ = self.set(ped, "set_pointerId", &mut [&mut id as *mut i32 as P], false);
            let _ = self.set(ped, "set_rawPointerPress", &mut [go], false);

            // A real tap: pointerDown now, pointerUp/Click in a later frame (`tap_up`). Same-frame down+up trained a
            // training tile instead of selecting it (live 2026-11-15: Speed, from Stamina selected).
            // Hover first: pointerEnter to what the pointer is over now (hit and parents). On PC the training tiles
            // take their "current" tile from hover (live 2026-11-15: without it, the tile shown when the screen opened
            // stayed the one a tap trains). No pointerExit and nothing kept between taps: keeping the previous objects
            // crashed the game in UnityPlayer.dll once a screen change had destroyed them (live 2026-11-15, 3 crashes).
            {
                // pointerExit to what the pointer was over and no longer is, then pointerEnter to what it is over now,
                // as the input module does (without exits the training tiles kept an old "current" tile: a tap on the
                // selected Wit didn't train, live 2026-11-15). The previous objects are held by GC handles and
                // checked alive first: sending to a destroyed one crashed the game in UnityPlayer.dll.
                let mut last = ENTERED.lock().unwrap();
                let now: Vec<usize> = chain.iter().map(|&g| g as usize).collect();
                let mut prev: Vec<usize> = Vec::new();
                for &h in last.iter() {
                    let g = (self.r.gchandle_get_target)(h);
                    if !g.is_null() && self.alive(g) {
                        prev.push(g as usize);
                    }
                    (self.r.gchandle_free)(h);
                }
                for &g in prev.iter().filter(|g| !now.contains(g)) {
                    let _ = self.dispatch(g as P, &self.exit, ped);
                }
                for &g in now.iter().filter(|g| !prev.contains(g)) {
                    let _ = self.dispatch(g as P, &self.enter, ped);
                }
                if !self.moved.method.is_null() {
                    for &g in now.iter() {
                        let _ = self.dispatch(g as P, &self.moved, ped);
                    }
                }
                *last = chain.iter().map(|&g| (self.r.gchandle_new)(g, false)).collect();
            }
            // pointerDown: up the parents until something handles it.
            let mut pressed: Option<P> = None;
            let mut down_n = 0;
            for &g in &chain {
                down_n = self.dispatch(g, &self.down, ped)?;
                if down_n > 0 {
                    pressed = Some(g);
                    break;
                }
            }
            // The object that takes clicks: the first one up the parents with a click handler.
            let mut click_target: Option<P> = None;
            for &g in &chain {
                if !self.handlers(g, &self.click)?.is_empty() {
                    click_target = Some(g);
                    break;
                }
            }
            let pressed = pressed.or(click_target);
            if let Some(p) = pressed {
                let _ = self.set(ped, "set_pointerPress", &mut [p], false);
            }
            // Keep the event data alive until the release (Boehm GC; the game objects stay referenced by the scene).
            let ped_handle = (self.r.gchandle_new)(ped, false);
            let info = json!({
                "hit": hit_name,
                "path": path,
                "pressed": pressed.map(|p| self.name_of(p)),
                "down": down_n,
                "screen": [w, h],
            });
            *PRESS.lock().unwrap() = Some(Press {
                ped_handle,
                pressed: pressed.map(|p| (self.r.gchandle_new)(p, false)),
                click_target: click_target.map(|p| p as usize),
                info: info.clone(),
            });
            Ok(info)
        }
    }

    /// Whether a UnityEngine.Object is still alive (its native object not destroyed).
    unsafe fn alive(&self, obj: P) -> bool {
        unsafe {
            if self.f_cached_ptr.is_null() {
                return true; // can't tell: assume alive (the field exists in every Unity version so far)
            }
            let mut v: usize = 0;
            (self.h.get_field_value)(obj, self.f_cached_ptr, &mut v as *mut usize as P);
            v != 0
        }
    }

    /// The release of the press `tap` started: pointerUp (and pointerClick on the click target), a few frames later.
    pub unsafe fn tap_up(&self) -> Result<Value, String> {
        unsafe {
            let Some(press) = PRESS.lock().unwrap().take() else {
                return Err("no press to release".into());
            };
            let ped = (self.r.gchandle_get_target)(press.ped_handle);
            let result = (|| -> Result<Value, String> {
                if ped.is_null() {
                    return Err("the press's event data was collected".into());
                }
                let (mut up_n, mut click_n) = (0, 0);
                if let Some(handle) = press.pressed {
                    let p = (self.r.gchandle_get_target)(handle);
                    if p.is_null() || !self.alive(p) {
                        // the screen changed during the press and destroyed it (a release would crash the game)
                        let mut v = press.info.clone();
                        v["up"] = json!(0);
                        v["click"] = json!(0);
                        v["tapped"] = json!(true);
                        v["message"] = json!("the pressed object was destroyed before the release");
                        return Ok(v);
                    }
                    up_n = self.dispatch(p, &self.up, ped)?;
                    if press.click_target == Some(p as usize) {
                        click_n = self.dispatch(p, &self.click, ped)?;
                    }
                }
                let mut v = press.info.clone();
                let down_n = v["down"].as_u64().unwrap_or(0);
                v["up"] = json!(up_n);
                v["click"] = json!(click_n);
                v["tapped"] = json!(click_n > 0 || up_n > 0 || down_n > 0);
                Ok(v)
            })();
            (self.r.gchandle_free)(press.ped_handle);
            if let Some(h) = press.pressed {
                (self.r.gchandle_free)(h);
            }
            result
        }
    }

    unsafe fn anchored(&self, s: &ScrollApi, rect: P) -> Result<[f32; 2], String> {
        unsafe {
            let mut managed_err = None;
            if !s.get_anchored.is_null() {
                match self.invoke(s.get_anchored, rect, &mut []) {
                    Ok(b) if !b.is_null() => return Ok(*((self.h.unbox)(b) as *const [f32; 2])),
                    Ok(_) => managed_err = Some("get_anchoredPosition returned null".to_string()),
                    Err(e) => managed_err = Some(e),
                }
            }
            if !s.ic_get_anchored.is_null() {
                let f: unsafe extern "C" fn(P, *mut [f32; 2]) = std::mem::transmute(s.ic_get_anchored);
                let mut v = [0f32; 2];
                f(rect, &mut v);
                return Ok(v);
            }
            Err(managed_err.unwrap_or_else(|| "anchoredPosition is unreachable".into()))
        }
    }

    unsafe fn set_anchored(&self, s: &ScrollApi, rect: P, mut v: [f32; 2]) -> Result<(), String> {
        unsafe {
            let mut managed_err = None;
            if !s.set_anchored.is_null() {
                match self.invoke(s.set_anchored, rect, &mut [v.as_mut_ptr() as P]) {
                    Ok(_) => return Ok(()),
                    Err(e) => managed_err = Some(e),
                }
            }
            if !s.ic_set_anchored.is_null() {
                let f: unsafe extern "C" fn(P, *const [f32; 2]) = std::mem::transmute(s.ic_set_anchored);
                f(rect, &v);
                return Ok(());
            }
            Err(managed_err.unwrap_or_else(|| "anchoredPosition is unreachable".into()))
        }
    }

    /// The nearest ScrollRect at or above `go` that scrolls vertically: (component, its game object).
    unsafe fn scroll_rect_above(&self, s: &ScrollApi, go: P) -> Result<Option<(P, P)>, String> {
        unsafe {
            for g in self.chain(go) {
                let Some(&sr) = self.components_of(g, s.type_object)?.first() else { continue };
                if !s.f_vertical.is_null() {
                    let mut vertical: u8 = 1;
                    (self.h.get_field_value)(sr, s.f_vertical, &mut vertical as *mut u8 as P);
                    if vertical == 0 {
                        continue; // a horizontal-only list inside the one we want
                    }
                }
                return Ok(Some((sr, g)));
            }
            Ok(None)
        }
    }

    /// Scroll the list under the point by moving its content's `anchoredPosition.y` by `dy` UI pixels (positive: the
    /// content moves up, the list scrolls down).
    pub unsafe fn scroll(&self, x: f64, y: f64, dy: f64) -> Result<Value, String> {
        unsafe {
            let s = self.scroll.as_ref().ok_or_else(|| format!("scrolling is not available: {}", self.scroll_err))?;
            let (w, h) = self.screen_size()?;
            let (ux, uy) = client_to_unity(x, y, w, h)
                .ok_or_else(|| format!("point {x},{y} is outside the {w}x{h} game screen"))?;
            let none = || json!({"scrolled": false, "message": "no ScrollRect under point", "screen": [w, h]});
            let (_ped, hit) = self.raycast(ux, uy)?;
            let Some((go, _)) = hit else { return Ok(none()) };
            let Some((sr, sr_go)) = self.scroll_rect_above(s, go)? else { return Ok(none()) };

            let content = if !s.get_content.is_null() {
                self.invoke(s.get_content, sr, &mut [])?
            } else {
                let mut c: P = null_mut();
                (self.h.get_field_value)(sr, s.f_content, &mut c as *mut P as P);
                c
            };
            let path = self.path_of(&self.chain(sr_go));
            if content.is_null() {
                return Ok(json!({"scrolled": false, "message": "the ScrollRect has no content", "scroll_rect": path}));
            }
            let before = self.anchored(s, content)?;
            if !s.stop_movement.is_null() {
                let _ = self.invoke(s.stop_movement, sr, &mut []); // kill inertia so the move is the whole story
            }
            self.set_anchored(s, content, [before[0], before[1] + dy as f32])?;
            let after = self.anchored(s, content).unwrap_or([before[0], before[1] + dy as f32]);
            Ok(json!({
                "scrolled": true,
                "scroll_rect": path,
                "before": before[1],
                "after": after[1],
                "screen": [w, h],
            }))
        }
    }
}
