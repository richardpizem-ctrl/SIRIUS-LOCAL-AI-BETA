"""Keep the normal Windows panel fully within its monitor work area."""
import sys

def clamp_bounds(bounds, area):
    """Tuples are x, y, width, height in physical pixels."""
    x, y, width, height = bounds
    left, top, aw, ah = area
    width, height = min(width, aw), min(height, ah)
    return (min(max(x, left), left + aw - width),
            min(max(y, top), top + ah - height), width, height)

def fit_native_form(form):
    from System.Drawing import Rectangle
    from System.Windows.Forms import Screen, FormWindowState
    if form.WindowState != FormWindowState.Normal:
        return
    bounds = form.Bounds
    work = Screen.FromControl(form).WorkingArea
    fitted = clamp_bounds((bounds.X, bounds.Y, bounds.Width, bounds.Height),
                         (work.X, work.Y, work.Width, work.Height))
    if fitted != (bounds.X, bounds.Y, bounds.Width, bounds.Height):
        form.Bounds = Rectangle(*fitted)

def install_workarea_guard(window):
    if sys.platform != "win32":
        return
    try:
        from System import Action
        form = window.native
        if form is None or not hasattr(form, "ResizeEnd"):
            return
        def fit(sender=None, args=None):
            try:
                fit_native_form(form)
            except Exception as exc:
                print(f"[UI_LAYOUT] Work-area adjustment unavailable: {exc}")
        def install():
            # ResizeEnd also fires when the user finishes moving the form.
            # Do not constrain maximized/minimized windows or interfere during drag.
            form.ResizeEnd += fit
            fit()
        if form.InvokeRequired:
            form.Invoke(Action(install))
        else:
            install()
    except Exception as exc:
        print(f"[UI_LAYOUT] Work-area guard unavailable: {exc}")
