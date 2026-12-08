module unit_1c1e8f (
    input clk,
    input rst_n,
    input x,
    output reg hit
);
  reg [2:0] h;
  reg [1:0] cnt;
  wire m = (cnt == 2'd3) && ({h, x} == 4'b0001);
  always @(posedge clk) begin
    if (!rst_n) begin h <= 3'd0; cnt <= 2'd0; hit <= 1'b0; end
    else begin
      hit <= m;
      if (m) begin h <= 3'd0; cnt <= 2'd0; end
      else begin
        h <= {h[1:0], x};
        if (cnt != 2'd3) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
