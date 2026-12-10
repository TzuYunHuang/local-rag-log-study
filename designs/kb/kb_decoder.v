module kb_decoder(input [1:0] sel, output reg [3:0] onehot, input dbg_in);
  always @(*) begin
    case (sel)
      2'd0: onehot = 4'b0001;
      2'd1: onehot = 4'b0010;
      2'd2: onehot = 4'b0100;
    endcase
  end
endmodule
