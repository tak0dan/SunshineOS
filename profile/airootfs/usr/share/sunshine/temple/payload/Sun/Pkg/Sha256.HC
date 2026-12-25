//SHA-256 in HolyC (FIPS 180-4). Sha256Hex(data,len,out) writes 64 hex digits and a 0 to out (65 bytes).
I64 sha_k[64]={0x428A2F98,0x71374491,0xB5C0FBCF,0xE9B5DBA5,0x3956C25B,0x59F111F1,0x923F82A4,0xAB1C5ED5,0xD807AA98,0x12835B01,0x243185BE,0x550C7DC3,0x72BE5D74,0x80DEB1FE,0x9BDC06A7,0xC19BF174,0xE49B69C1,0xEFBE4786,0x0FC19DC6,0x240CA1CC,0x2DE92C6F,0x4A7484AA,0x5CB0A9DC,0x76F988DA,0x983E5152,0xA831C66D,0xB00327C8,0xBF597FC7,0xC6E00BF3,0xD5A79147,0x06CA6351,0x14292967,0x27B70A85,0x2E1B2138,0x4D2C6DFC,0x53380D13,0x650A7354,0x766A0ABB,0x81C2C92E,0x92722C85,0xA2BFE8A1,0xA81A664B,0xC24B8B70,0xC76C51A3,0xD192E819,0xD6990624,0xF40E3585,0x106AA070,0x19A4C116,0x1E376C08,0x2748774C,0x34B0BCB5,0x391C0CB3,0x4ED8AA4A,0x5B9CCA4F,0x682E6FF3,0x748F82EE,0x78A5636F,0x84C87814,0x8CC70208,0x90BEFFFA,0xA4506CEB,0xBEF9A3F7,0xC67178F2};
I64 sha_h0[8]={0x6A09E667,0xBB67AE85,0x3C6EF372,0xA54FF53A,0x510E527F,0x9B05688C,0x1F83D9AB,0x5BE0CD19};

I64 ShaRot(I64 x,I64 n)
{
  return ((x>>n)|(x<<(32-n)))&0xFFFFFFFF;
}

U0 Sha256Hex(U8 *data,I64 len,U8 *out)
{
  I64 h[8],w[64],i,t,a,b,c,d,e,f,g,hh,t1,t2,s0,s1,blocks=(len+8)/64+1;
  U8 *buf=CAlloc(blocks*64);
  MemCpy(buf,data,len);
  buf[len]=0x80;
  for (i=0;i<8;i++)
    buf[blocks*64-1-i]=(len*8)>>(8*i);
  MemCpy(h,sha_h0,sizeof(h));
  for (t=0;t<blocks;t++) {
    for (i=0;i<16;i++)
      w[i]=buf[t*64+i*4]<<24|buf[t*64+i*4+1]<<16|buf[t*64+i*4+2]<<8|buf[t*64+i*4+3];
    for (i=16;i<64;i++) {
      s0=ShaRot(w[i-15],7)^ShaRot(w[i-15],18)^(w[i-15]>>3);
      s1=ShaRot(w[i-2],17)^ShaRot(w[i-2],19)^(w[i-2]>>10);
      w[i]=(w[i-16]+s0+w[i-7]+s1)&0xFFFFFFFF;
    }
    a=h[0];b=h[1];c=h[2];d=h[3];e=h[4];f=h[5];g=h[6];hh=h[7];
    for (i=0;i<64;i++) {
      s1=ShaRot(e,6)^ShaRot(e,11)^ShaRot(e,25);
      t1=(hh+s1+((e&f)^((~e)&g))+sha_k[i]+w[i])&0xFFFFFFFF;
      s0=ShaRot(a,2)^ShaRot(a,13)^ShaRot(a,22);
      t2=(s0+((a&b)^(a&c)^(b&c)))&0xFFFFFFFF;
      hh=g;g=f;f=e;e=(d+t1)&0xFFFFFFFF;d=c;c=b;b=a;a=(t1+t2)&0xFFFFFFFF;
    }
    h[0]=(h[0]+a)&0xFFFFFFFF;h[1]=(h[1]+b)&0xFFFFFFFF;h[2]=(h[2]+c)&0xFFFFFFFF;h[3]=(h[3]+d)&0xFFFFFFFF;
    h[4]=(h[4]+e)&0xFFFFFFFF;h[5]=(h[5]+f)&0xFFFFFFFF;h[6]=(h[6]+g)&0xFFFFFFFF;h[7]=(h[7]+hh)&0xFFFFFFFF;
  }
  Free(buf);
  for (i=0;i<8;i++)
    StrPrint(out+i*8,"%08X",h[i]);
}
