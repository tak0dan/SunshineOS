pragma ComponentBehavior: Bound
import qs.modules.common
import qs.services
import Quickshell.Hyprland
import QtQuick

Item {
    id: root
    visible: false
    width: 0
    height: 0

    function opts() {
        return Config.options.sunshineWindowMode;
    }
    function listed(json, address) {
        try {
            return JSON.parse(json || "[]").includes(address);
        } catch (_) {
            return false;
        }
    }
    function setFloating(address, enabled) {
        const action = enabled ? "enable" : "disable";
        Hyprland.dispatch(`hl.dsp.window.float({ window = "address:${address}", action = "${action}" })`);
    }
    function reconcileNewWindows() {
        if (opts().tiling)
            return;
        let tiled = [];
        try {
            tiled = JSON.parse(opts().tiledBeforeJson || "[]");
        } catch (_) {}
        let changed = false;
        for (const win of HyprlandData.windowList) {
            if (!win.floating && win.workspace?.name !== "special:sunshine-minimized" && !tiled.includes(win.address)) {
                tiled.push(win.address);
                setFloating(win.address, true);
                changed = true;
            }
        }
        if (changed)
            opts().tiledBeforeJson = JSON.stringify(tiled);
    }
    function setTiling(enabled) {
        const options = opts();
        if (options.tiling === enabled)
            return;
        let tiled = [];
        try {
            tiled = JSON.parse(options.tiledBeforeJson || "[]");
        } catch (_) {}
        if (!enabled) {
            tiled = HyprlandData.windowList.filter(win => !win.floating && win.workspace?.name !== "special:sunshine-minimized").map(win => win.address);
            options.tiledBeforeJson = JSON.stringify(tiled);
            options.tiling = false;
            for (const address of tiled)
                setFloating(address, true);
        } else {
            options.tiling = true;
            for (const address of tiled) {
                if (HyprlandData.windowByAddress[address])
                    setFloating(address, false);
            }
            options.tiledBeforeJson = "[]";
        }
    }
    function minimize(address) {
        const win = HyprlandData.windowByAddress[address];
        if (!win || !win.workspace)
            return;
        const origin = win.workspace.id > 0 ? win.workspace.id : (win.workspace.name && !win.workspace.name.startsWith("special:") ? `name:${win.workspace.name}` : null);
        if (origin === null)
            return;
        let minimized = [];
        try {
            minimized = JSON.parse(opts().minimizedJson || "[]");
        } catch (_) {}
        if (minimized.some(item => item.address === address))
            return;
        minimized.push({
            address,
            workspace: origin,
            title: win.title || win.class || "Window"
        });
        opts().minimizedJson = JSON.stringify(minimized);
        Hyprland.dispatch(`hl.dsp.window.move({ workspace = "special:sunshine-minimized", follow = false, window = "address:${address}" })`);
    }
    function restore(address) {
        let minimized = [];
        try {
            minimized = JSON.parse(opts().minimizedJson || "[]");
        } catch (_) {}
        const record = minimized.find(item => item.address === address);
        if (!record)
            return;
        const workspace = typeof record.workspace === "number" ? String(record.workspace) : JSON.stringify(record.workspace);
        Hyprland.dispatch(`hl.dsp.window.move({ workspace = ${workspace}, follow = true, window = "address:${address}" })`);
        Hyprland.dispatch(`hl.dsp.focus({ window = "address:${address}" })`);
        opts().minimizedJson = JSON.stringify(minimized.filter(item => item.address !== address));
        HyprlandData.updateAll();
    }
    function maximize(address) {
        Hyprland.dispatch(`hl.dsp.window.fullscreen({ window = "address:${address}", mode = "maximized", action = "toggle" })`);
    }
    function close(address) {
        Hyprland.dispatch(`hl.dsp.window.close({ window = "address:${address}" })`);
    }
    function move(address, dx, dy) {
        if (!dx && !dy)
            return;
        Hyprland.dispatch(`hl.dsp.window.move({ window = "address:${address}", x = ${Math.round(dx)}, y = ${Math.round(dy)}, relative = true })`);
    }

    Connections {
        target: HyprlandData
        function onWindowListChanged() {
            root.reconcileNewWindows();
        }
    }
}
