'use strict';
// A host supplies an initialized list UI and resolves the KM state names.
// No bundled runtime, transport, install logic or customer data.
async function fill(list, rows) {
    await list.setRowCount(rows.length);
    for (let i = 0; i < rows.length; i++) {
        const pair = rows[i];
        await list.setValue(i, 'Text1stCol', pair[0], 'Text');
        await list.setValue(i, 'Text2ndCol', pair[1], 'Text');
    }
}

async function connect(host, profile, model, hmi, report) {
    if (!profile || !model || profile.hmi !== hmi ||
        ['ID7','ID8'].indexOf(hmi) < 0 || model.system !== profile.system ||
        profile.system !== 'mgu' + hmi.slice(2) ||
        model.synthetic !== true || model.vehicle_installable !== false ||
        model.schema !== 'km.preview/1' || typeof report !== 'function') {
        throw new Error('Unpassendes KM-Profil');
    }
    const sections = host.getByName('KMSections');
    const readings = host.getByName('KMReadings');
    const state = host.getByName('ST_KMReadings');
    if (!sections || !readings || !state ||
        typeof sections.on !== 'function' || typeof sections.removeListener !== 'function' ||
        typeof host.openState !== 'function') throw new Error('KM-Menü fehlt');
    const pages = model.pages;
    if (!Array.isArray(pages) || pages.length !== 3 ||
        !pages.every(p => p && typeof p.title === 'string' && p.title.trim() &&
            Array.isArray(p.fields) && p.fields.length === 6 && p.fields.every(pair =>
                Array.isArray(pair) && pair.length === 2 &&
                pair.every(t => typeof t === 'string' && t.trim())))) {
        throw new Error('Ungültige Testdaten');
    }
    await fill(sections, pages.map(p => [p.title, 'TESTDATEN']));
    let closed = false;
    let pending = Promise.resolve();
    function select(event) {
        const row = event && event.row;
        if (closed || !Number.isInteger(row) || row < 0 || row >= pages.length) return;
        // The two-column list is shared. Never interleave rows across views.
        pending = pending.then(async function () {
            if (closed) return;
            await fill(readings, pages[row].fields);
            if (!closed) await host.openState(state);
        }).catch(report);
    }
    sections.on('action', select);
    return {
        flush: () => pending,
        close: () => {
            closed = true;
            sections.removeListener('action', select);
            return pending;
        }
    };
}

module.exports = {connect};
