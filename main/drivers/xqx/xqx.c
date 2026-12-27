// GPL-2.0-or-later. XQX driver entry for HP LaserJet M1005 MFP (and other
// XQX-family monochrome HP LaserJet models). Based on OpenPrinting foo2xqx.c.
//
// The PWG/URF raster decoder, 4x4 ordered dither and JBIG arithmetic encoder
// are identical to the ZjStream driver and are compiled a second time with
// XQX_MODE=1 so only the record/chunk framing differs.
#define XQX_MODE 1
#define raster xqx_raster
#include "../hp1020/raster.c"
