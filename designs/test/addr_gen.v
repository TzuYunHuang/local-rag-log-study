module addr_gen(input [15:0] base, input [15:0] off, input dbg_in, output [9:0] addr);
  assign addr = base + off;
endmodule
