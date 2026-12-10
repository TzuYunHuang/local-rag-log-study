module dma_ctrl(input [7:0] data, input dbg_in, output [7:0] chk);
  crc_unit u_crc (.d(data), .c(chk));
endmodule
