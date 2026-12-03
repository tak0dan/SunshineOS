// node tests/test_logic.js : the grid and dock-reorder arithmetic used by the QML
const assert = require("assert"), fs = require("fs"), path = require("path")
function lib(file, names) {
    const code = fs.readFileSync(path.join(__dirname, "..", file), "utf8").replace(/^\.pragma library\n/, "")
    return new Function(code + "\nreturn {" + names + "}")()
}
const G = lib("addons/desktop/files/grid.js", "overlaps,fits,freeCell,nearestFree,clamp,dropMoves")
const R = lib("addons/taskbar/files/reorder.js", "steps,moved")
const grid = { cols: 4, rows: 3 }, icon = (id, col, row, w = 1, h = 1) => ({ id, col, row, w, h })

assert(!G.fits(grid, 3, 0, 2, 1, [], ""))
assert(!G.fits(grid, -1, 0, 1, 1, [], ""))
assert(G.fits(grid, 0, 0, 1, 1, [icon("a", 0, 0)], "a"))
assert.deepStrictEqual(G.freeCell(grid, 1, 1, [icon("a", 0, 0)]), { col: 0, row: 1 })
assert.strictEqual(G.freeCell(grid, 1, 1, [icon("f", 0, 0, 4, 3)]), null)
assert.strictEqual(G.freeCell(grid, 5, 1, []), null)
assert.deepStrictEqual(G.nearestFree(grid, 1, 1, 3, 2, [icon("a", 3, 2)], ""), { col: 2, row: 2 })
assert.deepStrictEqual(G.clamp(grid, icon("a", 9, 9, 2, 2)), { col: 2, row: 1 })
const a = icon("a", 0, 0), b = icon("b", 1, 0), big = icon("big", 2, 0, 2, 2)
assert.deepStrictEqual(G.dropMoves(grid, [a, b, big], a, 0, 2), [[a, 0, 2]])
assert.deepStrictEqual(G.dropMoves(grid, [a, b, big], a, 1, 0), [[a, 1, 0], [b, 0, 0]])
assert.strictEqual(G.dropMoves(grid, [a, b, big], a, 2, 0), null)
assert.strictEqual(G.dropMoves(grid, [a, b, big], big, 0, 0), null)

assert.strictEqual(R.steps(61, 60), 1); assert.strictEqual(R.steps(-95, 60), -2); assert.strictEqual(R.steps(20, 60), 0)
assert.strictEqual(R.steps(100, 0), 0)
const pins = ["kitty", "firefox", "code"]
assert.deepStrictEqual(R.moved(pins, "kitty", 1), ["firefox", "kitty", "code"])
assert.deepStrictEqual(R.moved(pins, "CODE", -9), ["code", "kitty", "firefox"])
assert.deepStrictEqual(pins, ["kitty", "firefox", "code"])
assert.strictEqual(R.moved(pins, "kitty", -1), null)
assert.strictEqual(R.moved(pins, "absent", 1), null)
assert.deepStrictEqual(R.moved(["A", "a", "b", "c"], "b", -1), ["b", "A", "a", "c"])
console.log("logic: all assertions passed")
