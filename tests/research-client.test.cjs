const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const source = fs.readFileSync(path.join(__dirname, '..', 'research-client.js'), 'utf8');

function page(storage, backend) {
    const window = {};
    vm.runInNewContext(source, {
        window, location:{hostname:'localhost'},
        localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
        crypto, AbortController, setTimeout, clearTimeout,
        document:{readyState:'loading',addEventListener(){}},
        fetch: async (url, opts) => {
            backend.ids.push(opts.headers['X-Anonymous-ID']);
            if (url.endsWith('/consent')) {
                if (opts.method === 'PUT') {
                    if (backend.fail) throw new Error('offline');
                    backend.accepted = JSON.parse(opts.body).accepted;
                }
                return {ok:true,json:async()=>({accepted:backend.accepted,version:'midterm-v1'})};
            }
            backend.submissions.push(JSON.parse(opts.body));
            return {ok:true,json:async()=>({recorded:backend.accepted})};
        }
    });
    return window.ArkResearch;
}
test('UUID survives reload; consent gates training headers and assessment', async () => {
    const storage = new Map();
    const backend = {accepted:false,ids:[],submissions:[]};
    let client = page(storage,backend);
    await client.status();
    assert.equal(client.headers()['X-Anonymous-ID'],undefined);
    assert.equal((await client.assessment([1,0,2,0,1,2])).recorded,false);
    await client.consent(true);
    const id=client.headers()['X-Anonymous-ID'];
    assert.match(id,/^[0-9a-f-]{36}$/);
    const second=page(storage,backend);
    await second.status();
    assert.equal(second.headers()['X-Anonymous-ID'],id);
    await client.assessment([1,0,2,0,1,2]);
    assert.equal(backend.submissions.length,1);
    assert.equal(backend.submissions[0].instrument,'ark-self-check-v1');
    backend.fail=true;
    await assert.rejects(client.consent(false));
    assert.equal(second.headers()['X-Anonymous-ID'],undefined);
    client=page(storage,backend);
    await client.status();
    assert.equal(client.headers()['X-Anonymous-ID'],undefined);
    backend.fail=false;
    await client.consent(false);
    assert.equal(backend.accepted,false);
    await client.consent(true);
    assert.equal(client.headers()['X-Anonymous-ID'],id);
});
