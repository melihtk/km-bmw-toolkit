'use strict';
const assert = require('assert');
const EventEmitter = require('events');
const target = require('./target.json');
const model = require('./km-preview.json');
const {connect} = require('./lists');

class List extends EventEmitter {
    setRowCount(n) { this.rows = Array.from({length: n}, () => []); }
    setValue(i, key, value, type) {
        assert.strictEqual(type, 'Text');
        const col = ['Text1stCol','Text2ndCol'].indexOf(key);
        assert.ok(col >= 0);
        this.rows[i][col] = value;
    }
}
async function test() {
    const sections = new List();
    const readings = new List();
    const states = {KMSections: sections, KMReadings: readings, ST_KMReadings: {}};
    const opened = [];
    const host = {
        getByName: name => states[name],
        openState: state => {
            assert.strictEqual(state, states.ST_KMReadings);
            opened.push(readings.rows);
        }
    };
    const errors = [];
    for (const bad of [target.hmi === 'ID7' ? 'ID8' : 'ID7', 'ID4', 'ID85']) {
        let rejected = false;
        try { await connect(host, target, model, bad, e => errors.push(e)); }
        catch (e) { rejected = /Profil/.test(e.message); }
        assert.ok(rejected);
    }
    const binding = await connect(host, target, model, target.hmi, e => errors.push(e));
    assert.deepStrictEqual(sections.rows, model.pages.map(p => [p.title, 'TESTDATEN']));
    for (const row of [null, 3, -1, '0', 0, 1, 2]) sections.emit('action', {row});
    await binding.flush();
    assert.deepStrictEqual(opened, model.pages.map(p => p.fields));
    assert.deepStrictEqual(errors, []);
    sections.emit('action', {row: 0});
    await binding.close();
    assert.strictEqual(sections.listenerCount('action'), 0);
    assert.strictEqual(opened.length, 3);
    console.log('PASS', target.hmi, 'simulated list actions / 18 fields / isolation / close');
}
test().catch(err => { console.error(err); process.exitCode = 1; });
