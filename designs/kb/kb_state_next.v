module kb_state_next(input [1:0] st, input go, output reg [1:0] nx, input dbg_in);
  always @(*) begin
    if (st == 2'd0 && go) nx = 2'd1;
    else if (st == 2'd1) nx = 2'd2;
  end
endmodule
