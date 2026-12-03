.pragma library
// The desktop grid's arithmetic, free of QML so it can be tested. A box is {col, row, w, h, id}; grid is {cols, rows}.
function overlaps(c, r, w, h, o) { return c < o.col + o.w && c + w > o.col && r < o.row + o.h && r + h > o.row }
function fits(grid, c, r, w, h, list, except) {
    return c >= 0 && r >= 0 && c + w <= grid.cols && r + h <= grid.rows && !list.some(o => o.id !== except && overlaps(c, r, w, h, o))
}
// first free place column by column, or null when there is none
function freeCell(grid, w, h, list) {
    for (let c = 0; c < grid.cols; c++) for (let r = 0; r < grid.rows; r++) if (fits(grid, c, r, w, h, list, "")) return { col: c, row: r }
    return null
}
function nearestFree(grid, w, h, col, row, list, except) {
    let best = null, distance = Infinity
    for (let c = 0; c < grid.cols; c++) for (let r = 0; r < grid.rows; r++) {
        const d = (c - col) * (c - col) + (r - row) * (r - row)
        if (d < distance && fits(grid, c, r, w, h, list, except)) { best = { col: c, row: r }; distance = d }
    }
    return best
}
// keep a stored box on screen (a smaller monitor or a bigger cell size must not hide it); the stored place is not changed
function clamp(grid, box) {
    return { col: Math.max(0, Math.min(grid.cols - box.w, box.col)), row: Math.max(0, Math.min(grid.rows - box.h, box.row)) }
}
// what dropping a thing at (col, row) does: null when refused, else [[thing, col, row], ...]; two single icons swap
function dropMoves(grid, things, thing, col, row) {
    const at = clamp(grid, { col: col, row: row, w: thing.w, h: thing.h })
    const hit = things.filter(o => o.id !== thing.id && overlaps(at.col, at.row, thing.w, thing.h, o))
    const single = o => o.w === 1 && o.h === 1
    const swap = hit.length === 1 && single(thing) && single(hit[0])
    if (hit.length && !swap) return null
    const moves = [[thing, at.col, at.row]]
    if (swap) moves.push([hit[0], thing.col, thing.row])
    return moves
}
