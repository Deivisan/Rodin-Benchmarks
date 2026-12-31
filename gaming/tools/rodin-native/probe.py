import ctypes as c
s=c.CDLL('libSDL2.so');g=c.CDLL('libGL.so.1')
s.SDL_Init.argtypes=[c.c_uint32]; assert s.SDL_Init(0x20)==0
s.SDL_CreateWindow.argtypes=[c.c_char_p,c.c_int,c.c_int,c.c_int,c.c_int,c.c_uint32];s.SDL_CreateWindow.restype=c.c_void_p
w=s.SDL_CreateWindow(b'GPU readout',0,0,16,16,10);assert w
s.SDL_GL_CreateContext.argtypes=[c.c_void_p];s.SDL_GL_CreateContext.restype=c.c_void_p
assert s.SDL_GL_CreateContext(w);g.glGetString.argtypes=[c.c_uint];g.glGetString.restype=c.c_char_p
for e,n in [(0x1f00,'vendor'),(0x1f01,'renderer'),(0x1f02,'version')]:
 print(n, g.glGetString(e).decode())
s.SDL_Quit()
