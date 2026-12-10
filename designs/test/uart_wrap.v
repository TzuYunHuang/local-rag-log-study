module baud_gen(input clk, input rst_n, input en, output tick);
  reg [3:0] c;
  always @(posedge clk or negedge rst_n) if (!rst_n) c <= 0; else if (en) c <= c + 1;
  assign tick = &c;
endmodule
module uart_wrap(input clk, input rst_n, input dbg_in, output tick_o);
  baud_gen u_baud (.clk(clk), .rst_n(rst_n), .tick(tick_o));
endmodule
