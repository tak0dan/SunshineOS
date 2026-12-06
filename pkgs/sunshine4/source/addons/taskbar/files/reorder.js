.pragma library
// How many places a drag of `shift` pixels is worth, with buttons `step` pixels apart.
function steps(shift, step) { return step > 0 ? Math.round(shift / step) : 0 }
// The pinned list after the application `appId` was dragged `by` places among the pinned icons the dock shows. The dock shows one
// icon per application whatever the letter case, so double entries move together. Returns null when nothing changes.
function moved(pinned, appId, by) {
    const groups = []
    for (const id of pinned) {
        const key = id.toLowerCase()
        const found = groups.find(g => g.key === key)
        if (found) found.ids.push(id)
        else groups.push({ key: key, ids: [id] })
    }
    const from = groups.findIndex(g => g.key === String(appId).toLowerCase())
    if (from < 0) return null
    const to = Math.max(0, Math.min(groups.length - 1, from + by))
    if (to === from) return null
    groups.splice(to, 0, groups.splice(from, 1)[0])
    return [].concat(...groups.map(g => g.ids))
}
