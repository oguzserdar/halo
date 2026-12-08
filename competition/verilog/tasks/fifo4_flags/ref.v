module fifo4_flags (
  input clk,
  input rst,
  input push,
  input pop,
  output reg [2:0] count,
  output full,
  output empty
);
  assign full = (count == 3'd4);
  assign empty = (count == 3'd0);
  wire do_push = push && !full;
  wire do_pop = pop && !empty;
  always @(posedge clk) begin
    if (rst) count <= 3'd0;
    else if (do_push && !do_pop) count <= count + 3'd1;
    else if (do_pop && !do_push) count <= count - 3'd1;
  end
endmodule
