module kb_cmp(input [3:0] a, input [3:0] b, input en, output eq);
  assign eq = en & (a == b);
endmodule
module kb_top_a(input [3:0] p, input [3:0] q, output r, input dbg_in);
  kb_cmp u_cmp (.a(p), .b(q), .eq(r));
endmodule
