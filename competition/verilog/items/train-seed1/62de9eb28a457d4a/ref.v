module engine_5c388c (
    input clk,
    input reset,
    input ld,
    input shift,
    input [6:0] data,
    output ser_out
);
  reg [6:0] r;
  always @(posedge clk) begin
    if (reset) r <= 7'd0;
    else if (ld) r <= data;
    else if (shift) r <= {1'b0, r[6:1]};
  end
  assign ser_out = r[0];
endmodule
