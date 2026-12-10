module acc_sum(input [7:0] a, input [7:0] b, input dbg_in, output reg [3:0] sum);
  always @(*) sum = a + b;
endmodule
