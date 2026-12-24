The tests run a full garbage collection after each test file, before returning freed memory, which may lower the memory each test process holds between files.
