const { test } = require('node:test');
const assert = require('node:assert/strict');
const { summarize, read } = require('../shared/ark-research-profile.js');

function profile() {
    return {dataset:'development', training_count:4, modules:{
        theater:{completed:2}, battle:{completed:0}, soup:{completed:1},
        knowledge:{completed:1, correct:2, total:3}, assessment:{completed:7}
    }, latest_assessment:{score:83.33}};
}

test('reads four training modules separately from assessment and local counts', () => {
    assert.deepEqual(summarize(profile()), {training:4, coverage:3, accuracy:67, score:83.33});
});
test('returns no accuracy without scored questions and no assessment without a row', () => {
    const p = profile();
    p.modules.knowledge.correct = p.modules.knowledge.total = 0;
    p.latest_assessment = null;
    assert.deepEqual(summarize(p), {training:4, coverage:3, accuracy:null, score:null});
});
test('rejects formal and inconsistent profiles rather than inventing counts', () => {
    const p = profile();
    assert.throws(() => summarize({...p, dataset:'formal'}), /UNSUPPORTED_DATASET/);
    assert.throws(() => summarize({...p, training_count:5}), /INVALID_PROFILE/);
    p.modules.knowledge.correct = 4;
    assert.throws(() => summarize(p), /INVALID_PROFILE/);
});
test('does not query profile without affirmative consent or while sending is paused', async () => {
    const unreachable = () => assert.fail('profile must not be fetched');
    assert.equal(await read({status:async () => ({accepted:false}), profile:unreachable}), null);
    assert.equal(await read({status:async () => ({accepted:true}), headers:() => ({}), profile:unreachable}), null);
});
test('drops a response that returns after withdrawal and propagates transport failure', async () => {
    let accepted = true;
    const c = {
        status:async () => ({accepted:true}), headers:() => accepted ? {'X-Anonymous-ID':'fixture'} : {},
        profile:async () => { accepted = false; return profile(); }
    };
    assert.equal(await read(c), null);
    accepted = true;
    await assert.rejects(read({...c, profile:async () => {throw Error('offline');}}), /offline/);
    assert.deepEqual(await read({...c, profile:async () => profile()}), summarize(profile()));
});
