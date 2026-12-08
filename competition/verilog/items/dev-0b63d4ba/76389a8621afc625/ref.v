module block_fd6589 (
    input clk,
    input reset,
    input raw,
    output reg clean,
    output reg changed
);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (reset) begin clean <= 1'b1; cnt <= 2'd0; changed <= 1'b0; end
    else begin
      changed <= 1'b0;
      if (raw == clean) begin cnt <= 2'd0; end
      else if (cnt == 2'd2) begin clean <= raw; cnt <= 2'd0; changed <= 1'b1; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
