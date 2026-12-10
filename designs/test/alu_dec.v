module alu_dec(input [1:0] op, input [7:0] a, input dbg_in, output reg [7:0] y);
  always @(*) begin
    case (op)
      2'd0: y = a;
      2'd1: y = ~a;
      2'd2: y = a << 1;
    endcase
  end
endmodule
