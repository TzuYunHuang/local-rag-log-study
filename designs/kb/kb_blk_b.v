module kb_blk_b(input clk, input a, output reg y, input dbg_in);
  reg t;
  always @(posedge clk) begin t = a; y = t; end
endmodule
