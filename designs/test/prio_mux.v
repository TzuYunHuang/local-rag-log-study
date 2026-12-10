module prio_mux(input [3:0] req, input [7:0] d0, input [7:0] d1, input dbg_in, output reg [7:0] y);
  always @(*) begin
    if (req[0]) y = d0;
    else if (req[1]) y = d1;
  end
endmodule
