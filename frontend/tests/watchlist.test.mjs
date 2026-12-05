import test from 'node:test'
import assert from 'node:assert/strict'
import { normalizeRepository, parseWatchlist, toggleRepository, WATCHLIST_LIMIT } from '../src/watchlist.mjs'

test('canonical name ignores case and surrounding whitespace',()=>assert.equal(normalizeRepository('  Pallets/Flask '),'pallets/flask'))
test('rejects unsafe or malformed values',()=>{for(const s of ['https://github.com/a/b','a/..','a/.','a/b/c','a/b?x=1',null,'a/'])assert.equal(normalizeRepository(s),null)})
test('restores and deduplicates stored names',()=>assert.deepEqual(parseWatchlist('["A/B","a/b","bad","C/D"]'),['a/b','c/d']))
test('handles malformed or non-array storage',()=>{for(const s of ['{','null','{}',null])assert.deepEqual(parseWatchlist(s),[])})
test('toggle adds and removes without duplicates',()=>{const added=toggleRepository([],'A/B');assert.deepEqual(added,['a/b']);assert.deepEqual(toggleRepository(added,'a/B'),[])})
test('invalid names leave state unchanged',()=>{const items=['a/b'];assert.equal(toggleRepository(items,'bad'),items)})
test('limit enforced on read and add, removal still works',()=>{const items=Array.from({length:WATCHLIST_LIMIT+1},(_,i)=>`a/r${i}`);const saved=parseWatchlist(JSON.stringify(items));assert.equal(saved.length,WATCHLIST_LIMIT);assert.equal(toggleRepository(saved,'a/new'),saved);assert.equal(toggleRepository(saved,'a/r0').length,WATCHLIST_LIMIT-1)})
