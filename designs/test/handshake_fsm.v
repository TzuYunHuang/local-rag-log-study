module handshake_fsm(input req, input hold, input dbg_in, output ack);
  wire grant, busy;
  assign grant = req & ~busy;
  assign busy  = grant | hold;
  assign ack   = grant;
endmodule
