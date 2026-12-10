module kb_mux2(input s, input a, input b, output y);
  assign y = s ? a : b;
endmodule
module kb_top_c(input sel, input i0, input i1, output o, input dbg_in);
  kb_mux2 u_mux (.s(sel), .a(i0), .y(o));
endmodule
