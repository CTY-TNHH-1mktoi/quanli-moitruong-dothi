'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {setImmediate} = require('node:timers/promises');
const test = require('node:test');
const {runInNewContext} = require('node:vm');

class Element extends EventTarget {
  constructor(tag) {
    super();
    this.tag = tag;
    this.children = [];
  }

  get firstElementChild() { return this.children[0]; }
  cloneNode() { return new Element(this.tag); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  querySelector(tag) { return this.children.find((child) => child.tag === tag); }
  setAttribute() {}
  focus() {}
}

test('continuation follows the conversation for each location', async () => {
  const elements = Object.fromEntries([
    'chatForm', 'chatInput', 'chatMessages', 'chatSend', 'chatReset',
    'chatContinue', 'chatStop', 'chatStatus', 'chatError',
  ].map((id) => [id, new Element(id)]));
  const {chatForm, chatInput, chatMessages, chatSend, chatReset, chatContinue} = elements;
  chatMessages.append(new Element('welcome'));
  chatContinue.hidden = true;
  const document = new EventTarget();
  document.querySelector = (selector) => elements[selector.slice(1)] ?? null;
  document.querySelectorAll = () => [];
  document.createElement = (tag) => new Element(tag);
  const locations = {
    current: {MaDiaDiem: 'hanoi', Ten: 'Hà Nội'},
    ready: Promise.resolve(),
    setBusy() {},
  };
  const posts = [];
  const replies = [
    {reply: 'Phần đầu ở Hà Nội.', truncated: true},
    {reply: 'Câu trả lời trọn vẹn ở TP.HCM.', truncated: false},
    {reply: 'Phần còn lại ở Hà Nội.', truncated: false},
    {reply: 'Một câu trả lời còn dang dở.', truncated: true},
  ];
  const fetch = async (url, options) => {
    if (url === '/api/chat/status') return Response.json({state: 'ready'});
    assert.equal(url, '/api/chat');
    posts.push(JSON.parse(options.body));
    const result = replies.shift();
    assert.ok(result, 'unexpected chat request');
    const events = [{type: 'delta', text: result.reply}, {type: 'done', ...result}];
    return new Response(events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join(''), {
      headers: {'Content-Type': 'text/event-stream'},
    });
  };

  runInNewContext(readFileSync(require.resolve('../static/chat.js'), 'utf8'), {
    document, window: {EnvironmentLocation: locations}, location: {protocol: 'https:'},
    fetch, AbortController, TextDecoder, setTimeout, clearTimeout,
  });

  function selectLocation(MaDiaDiem, Ten) {
    locations.current = {MaDiaDiem, Ten};
    const event = new Event('locationchange');
    event.detail = locations.current;
    document.dispatchEvent(event);
  }

  async function send(element, event) {
    element.dispatchEvent(new Event(event));
    await setImmediate();
    assert.equal(chatSend.disabled, false);
    assert.equal(elements.chatError.hidden, true);
  }

  chatInput.value = 'Hỏi về Hà Nội.';
  await send(chatForm, 'submit');
  assert.equal(chatContinue.hidden, false);

  selectLocation('tphcm', 'TP.HCM');
  assert.equal(chatContinue.hidden, true);
  assert.equal(chatMessages.children.length, 1);
  chatInput.value = 'Hỏi về TP.HCM.';
  await send(chatForm, 'submit');
  assert.equal(chatContinue.hidden, true);
  assert.deepEqual(posts[1].history, []);

  selectLocation('hanoi', 'Hà Nội');
  assert.equal(chatMessages.children.at(-1).querySelector('p').textContent, 'Phần đầu ở Hà Nội.');
  assert.equal(chatContinue.hidden, false, 'the truncated reply should still be resumable');
  await send(chatContinue, 'click');
  assert.equal(posts[2].location, 'hanoi');
  assert.deepEqual(posts[2].history, [
    {role: 'user', content: 'Hỏi về Hà Nội.'},
    {role: 'assistant', content: 'Phần đầu ở Hà Nội.'},
  ]);
  assert.equal(chatContinue.hidden, true);

  chatInput.value = 'Hỏi tiếp về Hà Nội.';
  await send(chatForm, 'submit');
  assert.equal(chatContinue.hidden, false);
  chatReset.dispatchEvent(new Event('click'));
  selectLocation('tphcm', 'TP.HCM');
  assert.equal(chatMessages.children.at(-1).querySelector('p').textContent, 'Câu trả lời trọn vẹn ở TP.HCM.');
  assert.equal(chatContinue.hidden, true);
  selectLocation('hanoi', 'Hà Nội');
  assert.equal(chatMessages.children.length, 1);
  assert.equal(chatContinue.hidden, true);
});
