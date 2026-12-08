module core_fe873f_tbl (
    input clk,
    input rst,
    input x,
    output [1:0] y
);
  reg [2:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (rst) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 1'd0: st <= 3'd1; 1'd1: st <= 3'd1; endcase
        3'd1: case (x) 1'd0: st <= 3'd2; 1'd1: st <= 3'd2; endcase
        3'd2: case (x) 1'd0: st <= 3'd3; 1'd1: st <= 3'd3; endcase
        3'd3: case (x) 1'd0: st <= 3'd4; 1'd1: st <= 3'd4; endcase
        3'd4: case (x) 1'd0: st <= 3'd5; 1'd1: st <= 3'd5; endcase
        3'd5: case (x) 1'd0: st <= 3'd6; 1'd1: st <= 3'd6; endcase
        3'd6: case (x) 1'd0: st <= 3'd7; 1'd1: st <= 3'd6; endcase
        3'd7: case (x) 1'd0: st <= 3'd0; 1'd1: st <= 3'd0; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 2'd0;
      3'd1: o = 2'd0;
      3'd2: o = 2'd1;
      3'd3: o = 2'd1;
      3'd4: o = 2'd1;
      3'd5: o = 2'd1;
      3'd6: o = 2'd1;
      3'd7: o = 2'd2;
      default: o = 2'd0;
    endcase
  end
  assign y = o;
endmodule

module core_fe873f (
    input clk,
    input rst,
    input walk,
    output [1:0] lights
);
  wire [0:0] x_w = {walk};
  wire [1:0] y_w;
  core_fe873f_tbl u_tbl (.clk(clk), .rst(rst), .x(x_w), .y(y_w));
  assign {lights} = y_w;
endmodule
