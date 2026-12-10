module kb_undef_c(input [3:0] ad, output [7:0] q, input dbg_in);
  ram_macro u_ram (.addr(ad), .dout(q));
endmodule
