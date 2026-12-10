module kb_blk_a(input clk, input [3:0] d, output reg [3:0] q, input dbg_in);
  always @(posedge clk) q = d;
endmodule
