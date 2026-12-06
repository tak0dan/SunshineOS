import Quickshell
import Quickshell.Io

Scope {
    Process {
        command: ["/usr/bin/sunshine4", "repair"]
        stdout: StdioCollector {
            onStreamFinished: if (text.trim())
                console.info(text.trim())
        }
        stderr: StdioCollector {
            onStreamFinished: if (text.trim())
                console.warn(text.trim())
        }
        running: true
    }
}
