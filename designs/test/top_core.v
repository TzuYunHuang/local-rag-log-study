module adder8(input [7:0] a, input [7:0] b, input cin, output [7:0] s);
  assign s = a + b + {7'b0, cin};
endmodule
module top_core(input [7:0] x, input [7:0] y, input dbg_in, output [7:0] z);
  adder8 u_add (.a(x), .b(y), .s(z));
endmodule
