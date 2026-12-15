# Third-party licenses

`daemon-frame-capture/` includes code copied and reduced from the MangoHud
stable release `v0.8.4` (commit
`992103e4fb744897826de04ea00a2f71e7018214`). Copied files keep their original
license notices, with an explicit note identifying any changes made in the
reduction/adaptation. The notices are reproduced below.

## MangoHud — MIT License

Copyright (c) 2020 flightlessmango

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Applies to the MangoHud-derived files copied into `daemon-frame-capture/`
(see the copied-files table in `README.md`), including the GL shim/hooks,
the GLX/EGL loaders and the Vulkan layer plumbing, as reduced for frame
capture only.

## elfhacks — zlib-style license

```
/* elfhacks.h -- Various ELF run-time hacks
  version 0.4.1, March 9th, 2008

  Copyright (C) 2007-2008 Pyry Haulos

  This software is provided 'as-is', without any express or implied
  warranty.  In no event will the authors be held liable for any damages
  arising from the use of this software.

  Permission is granted to anyone to use this software for any purpose,
  including commercial applications, and to alter it and redistribute it
  freely, subject to the following restrictions:

  1. The origin of this software must not be misrepresented; you must not
     claim that you wrote the original software. If you use this software
     in a product, an acknowledgment in the product documentation would be
     appreciated but is not required.
  2. Altered source versions must be plainly marked as such, and must not be
     misrepresented as being the original software.
  3. This notice may not be removed or altered from any source distribution.

  Pyry Haulos <pyry.haulos@gmail.com>
*/
```

Applies to `include/elfhacks.h` and `src/elfhacks.c`, as copied from the
MangoHud stable tree (originating in `elfhacks` 0.4.1 by Pyry Haulos).
Any altered version in `daemon-frame-capture/` is plainly marked as such
in the file itself, per restriction 2 above.
