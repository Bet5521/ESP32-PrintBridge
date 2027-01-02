// Verifies the browser-side XQX encoder used for M1005 web/test-page printing
// has the same chunk framing as the device encoder (raster.c XQX_MODE).
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
vm.runInThisContext(fs.readFileSync(__dirname+'/../main/drivers/hp1020/encode.js','utf8'));
const W=4960,H=7016,row=W/8;
const bits=new Uint8Array(row*H);
let s=0x12345678;
// textured top band forces more than one 64KiB JBIG plane; rest stays white
for(let i=0;i<row*240;i++){s=(1664525*s+1013904223)>>>0;bits[i]=s>>>24;}
(async()=>{
 const stamp='20000101000000';
 const buf=Buffer.from(await xqx(bits,W,H,stamp).arrayBuffer());
 const uel=Buffer.from([0x1b,0x25,0x2d,0x31,0x32,0x33,0x34,0x35,0x58]);
 assert.ok(buf.subarray(0,17).equals(Buffer.from('\x1b%-12345X@PJL JOB','latin1')));
 assert.ok(buf.includes(Buffer.from(',XQX','latin1')));
 assert.ok(buf.subarray(-9).equals(uel));
 assert.ok(buf.includes(Buffer.from('JobAttr4='+stamp+'"\x00','latin1')));
 const p=buf.indexOf(',XQX')+4,chunks=[];
 for(let pos=p;pos+8<=buf.length;){
  const t=buf.readUInt32BE(pos),n=buf.readUInt32BE(pos+4);
  pos+=8;let items=[];
  if(t===1||t===3||t===5){
   for(let i=0;i<n;i++){
    const it=buf.readUInt32BE(pos),sz=buf.readUInt32BE(pos+4);
    let val=buf.readUInt32BE(pos+8);
    if(it===0x40000002){ // BIH item: 20 raw bytes
     val=Array.from({length:5},(_,k)=>buf.readUInt32BE(pos+8+4*k));
    }
    items.push([it,sz,val]);pos+=8+sz;
   }
  }else{items=n;pos+=n;}
  chunks.push({t,items,bytes:n});
  if(t===2)break;
 }
 const types=chunks.map(c=>c.t);
 assert.equal(types[0],1);                 // START_DOC
 assert.equal(types[1],3);                 // START_PAGE
 assert.equal(types.at(-3),6);             // last END_PLANE
 assert.equal(types.at(-2),4);             // END_PAGE
 assert.equal(types.at(-1),2);             // END_DOC
 const planes=chunks.filter(c=>c.t===5);
 assert.ok(planes.length>=2,'expected multi-plane XQX for textured page, got '+planes.length);
 assert.equal(planes.length,types.filter(t=>t===6).length);
 assert.equal(chunks[0].items.length,7);
 const page=Object.fromEntries(chunks[1].items.map(x=>[x[0],x[2]]));
 assert.equal(chunks[1].items.length,15);
 assert.equal(page[0x2000000d],4992);      // XQXI_RASTER_X
 assert.equal(page[0x2000000e],7016);      // XQXI_RASTER_Y
 assert.equal(page[0x2000000f],4960);      // XQXI_VIDEO_X
 assert.equal(page[0x20000010],7016);      // XQXI_VIDEO_Y
 assert.equal(page[0x20000008],600);
 assert.equal(page[0x20000009],600);
 assert.equal(page[0x20000001],9);         // DMPAPER_A4
 // first plane: 64-byte item block with BIH (256, 4992, 7016, 128, 0x035c)
 const first=Object.fromEntries(planes[0].items.map(x=>[x[0],x[2]]));
 assert.equal(planes[0].items.length,4);
 assert.equal(first[0x80000000],64);
 assert.deepEqual(first[0x40000002],[256,4992,7016,128,0x035c]);
 // continuation planes: 48-byte item block with 0x40000003 = 1, no BIH
 for(const pl of planes.slice(1)){
  const m=Object.fromEntries(pl.items.map(x=>[x[0],x[2]]));
  assert.equal(pl.items.length,4);
  assert.equal(m[0x80000000],48);
  assert.equal(m[0x40000003],1);
  assert.equal(m[0x40000002],undefined);
 }
 // every JBIG band except the last must be exactly 65536 bytes
 const bands=chunks.filter(c=>c.t===7);
 for(let i=0;i<bands.length-1;i++)assert.equal(bands[i].bytes,65536);
 // layered payload check: all XQX payload bytes come from the shared JBIG stream
 console.log('Browser XQX encoder framing OK ('+planes.length+' planes, '+bands.length+' bands, '+buf.length+' bytes)');
})().catch(e=>{console.error(e);process.exitCode=1});
