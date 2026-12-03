pragma Singleton
import QtQuick
import Quickshell

// What the desktop layers share: which screen is being typed on.
Singleton {
    // The wallpaper layer asks for the keyboard only while one of these is true, and Hyprland hands it over on the next click there.
    property string menuOn: ""      // a menu or the search is open on this screen
    property string noteHoverOn: "" // the pointer is over a note
    property string noteEditOn: ""  // a note is being written
    function wants(screen) { return menuOn === screen || noteHoverOn === screen || noteEditOn === screen }
}
