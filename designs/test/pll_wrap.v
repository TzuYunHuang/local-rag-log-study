module pll_wrap(input clk_in, input dbg_in, output clk_out);
  pll_core u_pll (.ref_clk(clk_in), .out_clk(clk_out));
endmodule
