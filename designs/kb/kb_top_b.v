module kb_fifo(input clk, input push, input pop, output full, output empty);
  assign full = push & ~pop;
  assign empty = pop & ~push;
endmodule
module kb_top_b(input clk, input w, input rd, output f, input dbg_in);
  kb_fifo u_fifo (.clk(clk), .push(w), .full(f));
endmodule
