module kb_arb(input r0, input r1, output g0, input dbg_in);
  wire t0, t1;
  assign t0 = r0 & ~t1;
  assign t1 = r1 | t0;
  assign g0 = t0;
endmodule
